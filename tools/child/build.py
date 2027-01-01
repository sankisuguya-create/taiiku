"""子どもの基準モデルと実用モデルのデータを書き出す。
使い方: python build.py <human-atlas/public のパス> → models/child9/reference.js・practical.js・report.json
手順と出典は docs/child-model.md。Anny と BodyParts3D の元データはリポジトリに置かない。"""
import sys, base64, pathlib, trimesh
from anatomy import *
ROOT=pathlib.Path(__file__).resolve().parents[2]; OUT=ROOT/'models'/'child9'; OUT.mkdir(parents=True,exist_ok=True)
S=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1))

def fix_joints(B,P):
    """Anny の関節の位置を、骨から測った比と皮膚の形で直す（ひざは高すぎ、股関節は広すぎ、肩は低すぎる）"""
    r=np.linalg.norm(P['hpL']-P['knL']); k=r/(r+np.linalg.norm(P['knL']-P['anL'])); B=dict(B)
    for s,x in(('.L',1),('.R',-1)):
        hp=B['upperleg01'+s].copy(); hp[0]=.068*x; an=B['foot'+s]; kn0=B['lowerleg01'+s]
        y=hp[1]+(an[1]-hp[1])*k; u=(y-kn0[1])/(an[1]-kn0[1]); B['upperleg01'+s]=hp; B['lowerleg01'+s]=kn0+(an-kn0)*u
        B['upperarm01'+s]=B['upperarm01'+s]+np.array([-.015*x,.012,0])
    return B
def fix_weights(W,v,P,R):
    """ひざの位置を直した分、太ももとすねの境目の重みを付け直す"""
    for s in 'LR':
        a,b,c,d=(IDX[n+s] for n in('hpT','hp','kn','an')); q=(v-P['kn'+s])@R['kn'+s]; leg=W[:,b]+W[:,c]; m=S((-q[:,1]+.03)/.06); W[:,b]=leg*(1-m); W[:,c]=leg*m
    return W

def main(src):
    A=Atlas(src); Pa,tip=adult_joints(A); Ra=adult_frames(Pa,tip)
    v,f,B,lab,vi,vw,info=generate(); B=fix_joints(B,Pa); P,R=frames(B); W=fix_weights(weights(lab,vi,vw,len(v)),v,P,R)
    off,Pz=zero_positions(P,R); z=zero_pose(v,W,P,R,Pz)
    # ---- 大人→子どもの対応（気をつけの姿勢の座標へ） ----
    sk=A.get('Skin')[0]; main_j=np.array(W.argmax(1)); nm=lambda *a:np.isin(main_j,[IDX[x] for x in a])
    segs=[('shL','elL'),('frL','wrL'),('hpL','knL'),('knL','anL'),('pelvis','spine2'),('spine2','neck')]
    def dseg(p,a,b): u=np.clip(((p-a)@(b-a))/((b-a)@(b-a)),0,1); return np.linalg.norm(p-a-u[:,None]*(b-a),axis=1)
    scale={'pelvis':.55,'spine2':.55}; D=np.stack([dseg(sk,Pa[a],Pa[b])*scale.get(a,1) for a,b in segs],1); who=D.argmin(1); who[(sk[:,0]<0)&(who<4)]=9   # 手足の断面は左側だけで測る
    limb={}
    for i,(a,b,kids,lo,hi) in enumerate([('shL','elL',('shL','shTL'),.35,.92),('frL','wrL',('frL','frTL','elL'),.1,.9),('hpL','knL',('hpL','hpTL'),.3,.92),('knL','anL',('knL',),.08,.9)]):
        La=np.linalg.norm(Pa[a]-Pa[b]); Lc=np.linalg.norm(Pz[a]-Pz[b]); ts=np.linspace(lo,hi,8)
        sa=section(((sk-Pa[a])@Ra[a])[who==i],La,ts); sc=section((z-Pz[a])[nm(*kids)],Lc,ts); limb[a]=(La,Lc,ts,sa,sc)
    limb['elL']=limb['frL']
    def mlimb(a,p):
        La,Lc,ts,sa,sc=limb[a]; q=(p-Pa[a])@Ra[a]; t=-q[:,1]/La; A_=np.stack([np.interp(t,ts,sa[:,i]) for i in range(4)],1); C_=np.stack([np.interp(t,ts,sc[:,i]) for i in range(4)],1)
        # 関節の中心（t=0,1）は軸の上に残す：端では中心のずれを使わない
        e=S(t/.15)*S((1-t)/.1); k=C_[:,2:]/A_[:,2:]; xz=q[:,[0,2]]*k+((C_[:,:2]-A_[:,:2]*k)*e[:,None])
        return np.stack([xz[:,0],-t*Lc,xz[:,1]],1)+Pz[a]
    J=['pelvis','spine','spine2','chest','neck','head']; ya=np.array([Pa[j][1] for j in J]); yc=np.array([Pz[j][1] for j in J])
    ya=np.r_[ya[0]-.2,ya]; yc=np.r_[yc[0]-.2*(yc[1]-yc[0])/(ya[2]-ya[1]),yc]
    ys=np.linspace(Pa['pelvis'][1],Pa['neck'][1]-.01,14)
    def tsec(pts,y,xm,h): q=pts[(np.abs(pts[:,1]-y)<h)&(np.abs(pts[:,0])<xm)]; return [(q[:,2].min()+q[:,2].max())/2,(q[:,2].max()-q[:,2].min())/2]
    za=np.array([tsec(sk,y,.07,.012) for y in ys]); zc=np.array([tsec(z,np.interp(y,ya,yc),.05,.012) for y in ys])
    wa=np.array([np.abs(sk[(np.abs(sk[:,1]-y)<.012)&(who>=4)&(who<9)&(np.abs(sk[:,0])<.172)][:,0]).max() for y in ys[2:8]]); torso=nm('pelvis','spine','spine2','chest')
    wc=np.array([np.abs(z[(np.abs(z[:,1]-np.interp(y,ya,yc))<.012)&torso][:,0]).max() for y in ys[2:8]])
    kx=np.r_[Pz['hpL'][0]/Pa['hpL'][0],wc/wa,Pz['shL'][0]/Pa['shL'][0]]; kxy=np.r_[Pa['hpL'][1],ys[2:8],Pa['shL'][1]]
    hs,hc=sk[sk[:,1]>Pa['head'][1]-.02],z[nm('head')]; top=lambda q:q[:,1].max()
    def mtorso(p):
        y=p[:,1]; out=np.zeros_like(p); out[:,1]=np.interp(y,ya,yc); out[:,0]=p[:,0]*np.interp(y,kxy,kx)
        ca,ha,cc,hc_=(np.interp(y,ys,a) for a in(za[:,0],za[:,1],zc[:,0],zc[:,1])); out[:,2]=(p[:,2]-ca)/ha*hc_+cc; return out
    def mhead(p):
        q=hs[hs[:,1]>Pa['head'][1]+.03]; r=hc[hc[:,1]>Pz['head'][1]+.02]; k=(top(hc)-Pz['head'][1])/(top(hs)-Pa['head'][1]); out=np.zeros_like(p)
        qq=q[(np.abs(q[:,0])<.05)]; rr=r[np.abs(r[:,0])<.04]; c=lambda a,i:((a[:,i].max()+a[:,i].min())/2,np.ptp(a[:,i])/2); xa=np.percentile(np.abs(q[:,0]),96); xc=np.percentile(np.abs(r[:,0]),93)
        (ca,ha),(cc,hc2)=c(qq,2),c(rr,2); out[:,0]=p[:,0]*xc/xa; out[:,1]=Pz['head'][1]+(p[:,1]-Pa['head'][1])*k; out[:,2]=(p[:,2]-ca)/ha*hc2+cc; return out
    dsh=Pz['shL']-mtorso(Pa['shL'][None])[0]
    mcl=lambda p:mtorso(p)+dsh*S(p[:,0]/Pa['shL'][0])[:,None]
    def msim(a,ref_a,ref_c): k=np.linalg.norm(ref_c)/np.linalg.norm(ref_a); return lambda p:((p-Pa[a])@Ra[a])*k+Pz[a]
    M={j:mtorso for j in('pelvis','spine','spine2','chest','neck')}; M['head']=mhead; M['clL']=mcl
    for a in('shL','elL','frL','hpL','knL'): M[a]=(lambda a:lambda p:mlimb(a,p))(a)
    M['wrL']=msim('wrL',Pa['f2aL']-Pa['wrL'],Pz['f2aL']-Pz['wrL'])
    for i in range(5):
        a,b=f'f{i}aL',f'f{i}bL'; L=Pz[b]-Pz[a]; M[a]=msim(a,Pa[b]-Pa[a],L); fc=z[nm(b)]; tl=np.array([0,Pz[b][1]-fc[:,1].min()-.004,0]); M[b]=msim(b,tip[i]-Pa[b],tl)
    fa=((sk[sk[:,1]<Pa['anL'][1]])[:,:]); fa=(fa[fa[:,0]>0]-Pa['anL'])@Ra['anL']; fc=z[nm('anL','toL')&(z[:,1]<Pz['anL'][1])]-Pz['anL']; lo_a,hi_a,lo_c,hi_c=fa.min(0),fa.max(0),fc.min(0),fc.max(0); ks=(hi_c-lo_c)/(hi_a-lo_a); ks[1]=lo_c[1]/lo_a[1]
    M['anL']=M['toL']=lambda p:(((p-Pa['anL'])@Ra['anL'])*ks+np.array([(lo_c[0]-lo_a[0]*ks[0]),0,lo_c[2]-lo_a[2]*ks[2]])*S(-((p-Pa['anL'])@Ra['anL'])[:,1]/.04)[:,None])+Pz['anL']
    # 背骨・股関節の前後の位置は、骨（椎間板・大腿骨頭）の位置に合わせる
    nz={j:mtorso(Pa[j][None])[0][2] for j in J[:5]}; nz['head']=mhead(Pa['head'][None])[0][2]
    for j in J: P[j]=P[j]*[1,1,0]+[0,0,nz[j]-Pz['pelvis'][2]+P['pelvis'][2]] if j!='pelvis' else P[j]
    off,Pz2=zero_positions(P,R); dz=Pz2['pelvis']-Pz['pelvis']
    assert np.allclose(zero_pose(v,W,P,R,Pz2),z,atol=.02)
    # ---- 骨 ----
    def side(n): return n.startswith('Left') or ' left ' in n
    sk_parts=[]   # (種類, 名前, 頂点, 面, 重み)
    bone_pts={}
    def add(kind,name,V,F,w,tri,mir):
        if len(F)>tri: V2,F2=fs.simplify(V.astype('f4'),F.astype('i4'),target_count=tri,agg=3); w=w[cKDTree(V).query(V2)[1]]; V,F=V2.astype(float),F2.astype(int)
        sk_parts.append((kind,name,V,F,w))
        if mir:
            w2=np.zeros_like(w)
            for n,i in IDX.items(): w2[:,IDX[n[:-1]+'R'] if n.endswith('L') else IDX[n]]+=w[:,i]
            sk_parts.append((kind,name.replace('Left','Right').replace('left','right'),V*[-1,1,1],F[:,::-1],w2))
    one=lambda j,n:np.tile(np.eye(len(NAMES))[IDX[j]],(n,1))
    for j,L in bones_of().items():
        for n in L:
            if n not in A.by: continue
            V,F=A.get(n); bone_pts.setdefault(j,[]).append(V); w=one(j,len(V))
            if n=='Left patella': w=one('knL',len(V))*.5+one('hpL',len(V))*.5; VV=(M['hpL'](V)+M['knL'](V))/2
            elif 'rib' in n or 'costal' in n: VV=M['chest'](V)
            else: VV=M[j](V)
            big=dict(pelvis=900,hpL=700,knL=500,shL=600,clL=700,head=700).get(j,220)
            if 'rib' in n or 'costal' in n: big=160
            if 'phalanx' in n: big=60
            add('bone',n,VV,F,w,big,side(n))
    tree={j:cKDTree(np.concatenate(q)) for j,q in bone_pts.items()}; tree['frL']=cKDTree(np.concatenate(bone_pts['frL']))
    for src_n,ja,js in MUS:
        V=[];F=[];n=0
        for x in src_n: a,b=A.get(x); V.append(a);F.append(b+n);n+=len(a)
        V=np.concatenate(V);F=np.concatenate(F)
        d=np.stack([tree[j].query(V)[0] for j in js],1); w=1/(d+.003)**3; w/=w.sum(1,keepdims=True)
        # 重みを筋の面に沿ってならす（急な折れを防ぐ）
        LL=lap(F,len(V)); 
        for _ in range(12): w=w*.4+(LL@w)*.6
        w/=np.maximum(w.sum(1,keepdims=True),1e-9); VV=sum(w[:,[i]]*M[j](V) for i,j in enumerate(js)); ww=np.zeros((len(V),len(NAMES)))
        for i,j in enumerate(js): ww[:,IDX[j]]+=w[:,i]
        add('muscle',ja,VV,F,ww,520,True)
    # ---- 皮膚からはみ出す分を測り、内側へ寄せる ----
    # 比べる皮膚は、その部品とつながる体節のものだけにする（気をつけの姿勢では手が太ももに触れているため）
    nz_=normals(z,f); rep={}; trunk=['pelvis','spine','spine2','chest','neck','clL','clR']; NEAR={}
    def near(js):
        out=set()
        for j in js:
            b,s_=(j[:-1],j[-1]) if j[-1] in 'LR' else (j,'')
            if b in('pelvis','spine','spine2','chest','neck','head'): out|=set(trunk)|({'head'} if b in('neck','head') else set())|({'hpTL','hpTR'} if b=='pelvis' else set())
            else: out|={x+s_ for x in {'cl':['cl','shT','sh'],'sh':['cl','shT','sh','el','frT'],'el':['sh','el','frT','fr','wr'],'fr':['sh','el','frT','fr','wr'],'hp':['hpT','hp','kn'],'kn':['hp','kn','an'],'an':['kn','an','to'],'to':['an','to']}.get(b,['fr','wr']+[f'f{i}{c}' for i in range(5) for c in 'ab'])}
            if b=='cl': out|=set(trunk)
            if b=='hp': out|={'pelvis'}
        return frozenset(out)
    def outside(V,key):
        if key not in NEAR: ix=np.where(W[:,[IDX[x] for x in key]].sum(1)>.5)[0]; NEAR[key]=(cKDTree(z[ix]),ix)
        t,ix=NEAR[key]; d,i=t.query(V,k=4); i=ix[i]; return np.einsum('nkj,nkj->nk',V[:,None]-z[i],nz_[i]).mean(1),i[:,0]
    for i,(kind,name,V,F,w) in enumerate(sk_parts):
        key=near([NAMES[j] for j in np.where(w.max(0)>.15)[0]]); s0=outside(V,key)[0]; rep.setdefault(kind,[]).append((name,float((s0>.001).mean()),float(s0.max()*1000)))
        for _ in range(4):
            s1,k=outside(V,key); s1=s1+.0025; m=s1>0; V=V.copy(); V[m]-=nz_[k[m]]*s1[m,None]
        sk_parts[i]=(kind,name,V,F,w)
    for k,L in rep.items(): print(k,'はみ出し（補正前）平均 %.1f%%'%(100*np.mean([a[1] for a in L])),'大きい順',sorted(L,key=lambda a:-a[2])[:8])
    # ---- 服：体の細部はならして、体操服としてふくらませる（体の細部は書き出さない） ----
    fa_=f; LL=lap(fa_,len(z)); al=lambda a,b:-(z[:,1]-Pz[a][1])/np.linalg.norm(off[b])
    armw=W[:,[IDX[x+s_] for s_ in 'LR' for x in('sh','el','fr','frT','wr')]].sum(1)+W[:,[IDX[f'f{i}{c_}{s_}'] for i in range(5) for c_ in 'ab' for s_ in 'LR']].sum(1)
    legw=W[:,[IDX[x+s_] for s_ in 'LR' for x in('hp','hpT','kn','an','to')]].sum(1); hdw=W[:,IDX['head']]; isarm=armw+W[:,IDX['shTL']]+W[:,IDX['shTR']]>.5; isleg=legw>.5
    isT=~isarm&~isleg&(hdw<.5); rel=z-Pz['head']
    # 境目を表す値（0の所が縁）。正の側がその服
    s_sleeve=np.where(isarm,.55-al('shL','elL'),9.); s_short=np.where(isleg,.5-al('hpL','knL'),9.); s_waist=np.where(isT|isleg,Pz['spine'][1]+.012-z[:,1],-9.)
    s_neck=Pz['neck'][1]+.004+.10*(Pz['neck'][2]-z[:,2])*1.5-z[:,1]; s_hair=np.where(hdw>.3,rel[:,1]-(.012+1.02*(rel[:,2]-.012)),-9.); s_shoe=np.where(isleg,Pz['anL'][1]+.014-z[:,1],-9.)
    def snap(Vs,sv,F,lim):
        """縁をまたぐ辺の、縁に近い方の頂点を縁の上へ動かす"""
        e=np.unique(np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),1),axis=0); a_,b_=sv[e[:,0]],sv[e[:,1]]; k=(a_*b_<0)&(np.abs(a_)<lim)&(np.abs(b_)<lim); e=e[k]; t=np.abs(sv[e[:,0]])/(np.abs(sv[e[:,0]])+np.abs(sv[e[:,1]]))
        near_=np.where(t<.5,e[:,0],e[:,1]); far=np.where(t<.5,e[:,1],e[:,0]); u=np.where(t<.5,t,1-t); best={}
        for n_,f_,x in zip(near_,far,u):
            if n_ not in best or x<best[n_][1]: best[n_]=(f_,x)
        i=np.array(list(best)); j=np.array([best[q][0] for q in best]); x=np.array([best[q][1] for q in best])[:,None]
        out=[]
        for A_ in Vs: A_=A_.copy(); A_[i]=A_[i]*(1-x)+A_[j]*x; out.append(A_)
        sv=sv.copy(); sv[i]=0; return out,sv
    vz,vb=z.copy(),v.copy(); S_={}
    for nme,sv,lim in(('sleeve',s_sleeve,.5),('short',s_short,.5),('waist',s_waist,.1),('neck',s_neck,.1),('hair',s_hair,.1),('shoe',s_shoe,.1)): (vz,vb),S_[nme]=snap([vz,vb],sv,f,lim)
    shirt=(isT|isarm)&(S_['sleeve']>=0)&(S_['neck']>=0)&(S_['waist']<=0); shorts=(isT|isleg)&(S_['short']>=0)&(S_['waist']>=0); hair=(hdw>.3)&(S_['hair']>=0); shoe=isleg&(S_['shoe']>=0)
    cloth=(shirt|shorts).astype(float); k=(shirt|shorts|shoe).astype(float)
    for _ in range(3): k=np.minimum(k,LL@k)
    flat=(shirt&isT).astype(float)                              # 胴は特に強くならす
    for _ in range(3): flat=np.minimum(flat,LL@flat)
    def dress(X):
        sm=X.copy()
        for _ in range(25): sm=sm*.3+(LL@sm)*.7
        X2=X*(1-k[:,None])+sm*k[:,None]; sm=X2.copy()
        for _ in range(160): sm=sm*(1-.8*flat[:,None])+(LL@sm)*.8*flat[:,None]
        n1=normals(sm,f); amt=cloth*.008+flat*.004+shoe*.007+hair*.010
        for _ in range(2): amt=amt*.5+(LL@amt)*.5
        return sm+n1*amt[:,None]
    zz=dress(vz); vbd=dress(vb)
    fm=lambda q,all_=True:(q[f].all(1))
    fcol=np.zeros(len(f),int); fcol[fm(shirt)]=1; fcol[fm(shorts)]=2; fcol[fm(hair)]=3; fcol[fm(shoe)]=4
    # 目玉・口の中など、表から見えない部品を落とす
    comp=trimesh.graph.connected_components(f[:,[0,1]].tolist()+f[:,[1,2]].tolist(),nodes=np.arange(len(z))); comp=sorted(comp,key=len,reverse=True); print('皮膚の部品',[len(c) for c in comp][:6])
    data=dict(z=z,zz=zz,vb=vbd,P=P,R=R,f=f,W=W,fcol=fcol,limbs=(armw+W[:,IDX['shTL']]+W[:,IDX['shTR']],legw),off=off,Pz=Pz2,dz=dz,parts=sk_parts,info=info,rep=rep,comp=[np.array(c) for c in comp]); 
    if len(sys.argv)>2: import pickle; pickle.dump(data,open(sys.argv[2],'wb'))
    return data

# ---- 書き出し ----
b64=lambda a:base64.b64encode(a.tobytes()).decode()
def pack(V,F,W,**ex):
    """位置は 1.25/32767 刻み（約0.04mm）の16ビット。重みは大きい順に4つ、255で割る"""
    o=np.argsort(-W,1)[:,:4]; w=np.take_along_axis(W,o,1); w/=w.sum(1,keepdims=True); q=np.round(w*255).astype(int); q[:,0]+=255-q.sum(1)
    assert np.abs(V).max()<1.25*2 and len(V)<65536*16
    d=dict(n=len(V),t=len(F),p=b64(np.round(V/2.5*32767).astype('<i2')),i=b64(F.astype('<u4' if len(V)>65535 else '<u2')),big=len(V)>65535,j=b64(o.astype('u1')),w=b64(q.astype('u1')))
    for k,x in ex.items(): d[k]=b64(np.asarray(x).astype('u1'))
    return d
def emit(d):
    z,zz,f,W,fcol=d['z'],d['zz'],d['f'],d['W'],d['fcol']; off,Pz=d['off'],d['Pz']
    k=1.6/np.ptp(z[:,1]); y0=z[:,1].min(); hip=Pz['pelvis']; tf=lambda V:(V-[0,y0,0])*k
    joints={n:[round(float(x*k),5) for x in off[n]] for n in NAMES}; joints['pelvis']=[0,round(float((hip[1]-y0)*k),5),0]
    shift=np.array([0,0,hip[2]*k])
    tf2=lambda V:tf(V)-shift
    names=dict(TREE); idx=lambda *a:[IDX[x] for x in a]
    # 皮膚：いちばん大きい部品と目玉だけを使う
    main_c=d['comp'][0]; eyes=[c for c in d['comp'][1:] if len(c)==72]; keep=np.zeros(len(z),bool); keep[main_c]=True
    def sub(V,mask,F,*rest): ix=np.where(mask)[0]; m=-np.ones(len(V),int); m[ix]=np.arange(len(ix)); F2=F[mask[F].all(1)]; return V[ix],m[F2],*[r[ix] for r in rest]
    V,F,w,zb,vb=sub(zz,keep,f,W,z,d['vb']); fc=fcol[keep[f].all(1)]
    from scipy.spatial import cKDTree as KT
    # 面ごとに色を決め、色の境目で頂点を分ける（境目をはっきりさせる）
    # 法線は色で分ける前の面でならす
    enc=lambda n:np.round(n*127).astype('i1').view('u1')
    nn=normals(V,F); key=F*16+fc[:,None]; u,inv=np.unique(key.ravel(),return_inverse=True)
    ref=dict(skin=pack(tf2(V[u//16]),inv.reshape(-1,3),w[u//16],c=u%16,nr=enc(nn[u//16])))
    ev=np.concatenate([z[c_] for c_ in eyes]); mp=-np.ones(len(z),int); mp[np.concatenate(eyes)]=np.arange(len(ev)); ef=f[(mp[f]>=0).all(1)]
    ec=np.concatenate([(z[c_][:,2]>z[c_][:,2].max()-.0035).astype(int) for c_ in eyes]); ref['eyes']=pack(tf2(ev),mp[ef],np.concatenate([W[c_] for c_ in eyes]),c=ec)
    for kind in('bone','muscle'):
        V_,F_,w_,g,n,lst=[],[],[],[],0,[]
        for kd,name,a,b,ww in d['parts']:
            if kd!=kind: continue
            V_.append(a);F_.append(b+n);w_.append(ww);g.append(np.full(len(a),len(lst)%256));n+=len(a);lst.append([name,len(a)])
        ref[kind]=pack(tf2(np.concatenate(V_)),np.concatenate(F_),np.concatenate(w_)); ref[kind]['parts']=lst
    # ---- 実用版：形だけを残して面を減らす。色は今のドール型の約束（右＝濃い・左＝明るい・腕の裏・手のひら＝肌色） ----
    # 腕を開いた姿勢で減らす（気をつけの姿勢だと、手と太ももの面がくっつく）
    Q,Fs=fs.simplify(vb.astype('f4'),F.astype('i4'),target_count=3000,agg=7); Q=Q.astype(float); Fs=Fs.astype(int)
    dd,ii=KT(vb).query(Q,k=3); iw=1/(dd+1e-5); ws=(w[ii]*iw[:,:,None]).sum(1); ws/=ws.sum(1,keepdims=True)
    def snapq(Q,ws,sv,F,lim=1):
        e=np.unique(np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),1),axis=0); a_,b_=sv[e[:,0]],sv[e[:,1]]; kk=(a_*b_<0)&(np.abs(a_)<lim)&(np.abs(b_)<lim); best={}
        for (p_,q_) in e[kk]:
            t=abs(sv[p_])/(abs(sv[p_])+abs(sv[q_])); n_,f_,x=(p_,q_,t) if t<.5 else (q_,p_,1-t)
            if x<best.get(n_,(0,.45))[1]: best[n_]=(f_,x)
        Q,ws,sv=Q.copy(),ws.copy(),sv.copy(); Q0,w0=Q.copy(),ws.copy()
        for n_,(f_,x) in best.items(): Q[n_]=Q0[n_]*(1-x)+Q0[f_]*x; ws[n_]=w0[n_]*(1-x)+w0[f_]*x; sv[n_]=0
        return Q,ws,sv
    g=lambda *b_:ws[:,idx(*b_)].sum(1); ALLF=lambda s_:[f'f{i}{c_}{s_}' for i in range(5) for c_ in 'ab']
    LIMB={}
    for s_ in 'RL':
        for nme,js_ in(('arm',['sh','shT','el','fr','frT','wr']),('leg',['hp','hpT','kn','an','to'])):
            sv=g(*[x+s_ for x in js_],*(ALLF(s_) if nme=='arm' else []))-.5; Q,ws,sv=snapq(Q,ws,sv,Fs); LIMB[nme+s_]=sv
    Vs=zero_pose(Q,ws,d['P'],d['R'],d['Pz'])
    for s_ in 'RL':     # 腕の表裏・手のひらと甲の境目（腕の中心線より後ろ＝裏）
        sv=np.where(LIMB['arm'+s_]>=0,(Vs[:,2]-Pz['sh'+s_][2])*20,9); Q,ws,sv=snapq(Q,ws,sv,Fs,2); Vs=zero_pose(Q,ws,d['P'],d['R'],d['Pz']); LIMB['back'+s_]=sv
        sv=g('wr'+s_,*ALLF(s_))-.5; Q,ws,sv=snapq(Q,ws,sv,Fs); Vs=zero_pose(Q,ws,d['P'],d['R'],d['Pz']); LIMB['hand'+s_]=sv
    sv=g('head')-.5; Q,ws,sv=snapq(Q,ws,sv,Fs); Vs=zero_pose(Q,ws,d['P'],d['R'],d['Pz'])
    role=np.zeros(len(Fs),int); al_=lambda q:(q[Fs].mean(1)>=0)  # 0胴 1頭 2右 3左 4右腕の裏 5左腕の裏 6手のひら 7手の甲
    role[al_(sv)]=1
    for s_,a,b in(('R',2,4),('L',3,5)):
        A_=al_(LIMB['arm'+s_]); H_=al_(LIMB['hand'+s_]); bk=Vs[Fs][:,:,2].mean(1)<Pz['sh'+s_][2]; role[A_]=np.where(bk[A_],b,a); role[H_]=np.where(bk[H_],7,6); role[al_(LIMB['leg'+s_])]=a
    ns=normals(Vs,Fs); key=Fs*16+role[:,None]; u,inv=np.unique(key.ravel(),return_inverse=True)
    use=dict(body=pack(tf2(Vs[u//16]),inv.reshape(-1,3),ws[u//16],c=u%16,nr=enc(ns[u//16])))
    # 形の差（実寸 mm）：基準の皮膚と実用版の面のあいだの距離
    a,b_=trimesh.Trimesh(V,F,process=False),trimesh.Trimesh(Vs,Fs,process=False)
    _,d1,_=trimesh.proximity.closest_point(b_,V[::3]); _,d2,_=trimesh.proximity.closest_point(a,Vs); dist=np.r_[d1,d2]*1000
    hc=V[w[:,IDX['head']]>.5]; rng=np.random.default_rng(0)
    meta=dict(names=NAMES,parent=[IDX[p] if p else -1 for _,p in TREE],joints=joints,realHeight=HEIGHT_M,scale=float(k),
      headC=[round(float(x),4) for x in ((tf2(hc).max(0)+tf2(hc).min(0))/2-tf2(Pz['head'][None])[0])],headR=[round(float(x),4) for x in np.ptp(tf2(hc),axis=0)/2],
      handTip=[round(float(x*k),4) for x in (Pz['f2bL']-Pz['wrL'])], footFront=float((z[W[:,IDX['toL']]>.3][:,2].max()-Pz['anL'][2])*k))
    rep=dict(realHeight=d['info'],shape_mm=dict(mean=round(float(dist.mean()),2),p95=round(float(np.percentile(dist,95)),2),max=round(float(dist.max()),2)),
      triangles=dict(reference_skin=len(F),reference_bone=ref['bone']['t'],reference_muscle=ref['muscle']['t'],practical=len(Fs)),
      outside={k_:round(float(np.mean([a_[1] for a_ in L])*100),1) for k_,L in d['rep'].items()})
    head='// 生成物：tools/child/build.py で作る。直接直さない。出典と利用条件は docs/child-model.md（Anny: Apache 2.0 / BodyParts3D: CC BY 4.0, DBCLS）\n'
    js=lambda n,o:(OUT/n).write_text(head+o+'\n',encoding='utf-8'); J=lambda o:json.dumps(o,ensure_ascii=False,separators=(',',':'))
    js('practical.js','window.CHILD9='+J(dict(meta=meta,use=use))+';'); js('reference.js','window.CHILD9_REF='+J(ref)+';')
    (OUT/'report.json').write_text(json.dumps(rep,ensure_ascii=False,indent=1),encoding='utf-8'); print(json.dumps(rep,ensure_ascii=False)); print(meta['joints'],meta['headC'],meta['headR'])
if __name__=='__main__': emit(main(sys.argv[1]))
