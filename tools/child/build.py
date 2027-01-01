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

def EYE(z,f):
    """本人の左の目玉の中心"""
    comp=trimesh.graph.connected_components(np.r_[f[:,[0,1]],f[:,[1,2]]],nodes=np.arange(len(z))); e=[z[c] for c in comp if len(c)==72]; c=[(a.min(0)+a.max(0))/2 for a in e]; return max(c,key=lambda q:q[0])

class Surface:
    """点から面までの、符号つきの距離（外が正）と外向きの向き。近い頂点のまわりの三角形だけを調べる"""
    def __init__(s,V,F,k=3):
        s.V,s.F,s.k=V,F,k; used=np.unique(F); s.ix=used; s.t=cKDTree(V[used]); m=max(np.bincount(F.ravel())); s.nb=-np.ones((len(V),m),int); c=np.zeros(len(V),int)
        for i,t in enumerate(F):
            for a in t: s.nb[a,c[a]]=i; c[a]+=1
        s.vn=normals(V,F)
    def __call__(s,X):
        _,i=s.t.query(X,k=s.k); c=s.nb[s.ix[i]].reshape(len(X),-1); r,q=np.where(c>=0); fi=c[r,q]; cp=trimesh.triangles.closest_point(s.V[s.F[fi]],X[r]); d=np.linalg.norm(cp-X[r],axis=1)
        o=np.lexsort((d,r)); first=np.r_[True,np.diff(r[o])>0]; j=o[first]; cp,d,fi=cp[j],d[j],fi[j]
        bc=trimesh.triangles.points_to_barycentric(s.V[s.F[fi]],cp); n=(s.vn[s.F[fi]]*np.clip(np.nan_to_num(bc),0,1)[:,:,None]).sum(1); n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-9); return d*np.sign(np.einsum('ij,ij->i',X-cp,n)),n

def sheet(rows,thick):
    """縦横に並んだ点（rows[u][v]）と内向きの法線から、厚みのある板を作る"""
    G=np.array([[q[0] for q in r] for r in rows]); N=np.array([[q[1] for q in r] for r in rows]); nu,nv=G.shape[:2]; e=np.minimum(1,np.minimum.outer(np.minimum(np.arange(nu),np.arange(nu)[::-1]),np.full(nv,9))/1.5); e=np.minimum(e,np.minimum(np.arange(nv),np.arange(nv)[::-1])[None]/1.5)
    top_=G; bot=G+N*thick*np.clip(e,.08,1)[:,:,None]; V=np.r_[top_.reshape(-1,3),bot.reshape(-1,3)]; n=nu*nv; F=[]
    for i in range(nu-1):
        for j in range(nv-1): a,b,c,d=i*nv+j,i*nv+j+1,(i+1)*nv+j+1,(i+1)*nv+j; F+=[[a,b,c],[a,c,d],[a+n,c+n,b+n],[a+n,d+n,c+n]]
    ring=[(0,j) for j in range(nv)]+[(i,nv-1) for i in range(1,nu)]+[(nu-1,j) for j in range(nv-2,-1,-1)]+[(i,0) for i in range(nu-2,0,-1)]
    for p_,q_ in zip(ring,ring[1:]+ring[:1]): a,b=p_[0]*nv+p_[1],q_[0]*nv+q_[1]; F+=[[a,b+n,b],[a,a+n,b+n]]
    F=np.array(F); return (V,F) if np.einsum('ij,ij->i',V[F[:,0]],np.cross(V[F[:,1]],V[F[:,2]])).sum()>0 else (V,F[:,::-1])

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
    CH=[]; eye_c=EYE(z,f); eye_a=A.get('Left sclera')[0]; eye_a=(eye_a.min(0)+eye_a.max(0))/2
    def mhead(p):
        """前（顔）は あご・目・頭頂、後ろは 後頭の関節・頭頂 を対応させる。子どもは顔の割合が小さく、脳の入る部分が大きい"""
        q=hs[hs[:,1]>Pa['head'][1]+.03]; r=hc[hc[:,1]>Pz['head'][1]+.02]; qq=q[(np.abs(q[:,0])<.05)]; rr=r[np.abs(r[:,0])<.04]; c=lambda a,i:((a[:,i].max()+a[:,i].min())/2,np.ptp(a[:,i])/2)
        # 鼻を除いた額の高さで前後を測る
        qf=qq[qq[:,1]>eye_a[1]+.012]; rf=rr[rr[:,1]>eye_c[1]+.010]; (ca,ha),(cc,hc2)=c(qf,2),c(rf,2); xa=np.percentile(np.abs(q[q[:,1]>eye_a[1]+.03][:,0]),98); xc=np.percentile(np.abs(r[r[:,1]>eye_c[1]+.025][:,0]),98)
        def chin(pts,eye,k):   # 額から下へ、顔の前の面が大きく後ろへ下がる高さ＝あごの下
            c_=pts[np.abs(pts[:,0])<.02*k]; zf=lambda y:c_[np.abs(c_[:,1]-y)<.006*k][:,2].max(); ys_=np.arange(eye[1]-.055*k,eye[1]-.16*k,-.002*k); m0=zf(ys_[0])
            for y in ys_:
                if zf(y)<m0-.030*k: return y
            raise ValueError('あごが見つからない')
        kk=(top(hc)-Pz['head'][1])/(top(hs)-Pa['head'][1]); chin_a=chin(sk,eye_a,1); chin_c=chin(z,eye_c,kk); CH.append((chin_a,eye_a[1],top(hs),chin_c,eye_c[1],top(hc)))
        front=S((p[:,2]-Pa['head'][2])/.05); yb=Pz['head'][1]+(p[:,1]-Pa['head'][1])*(top(hc)-Pz['head'][1])/(top(hs)-Pa['head'][1])
        yf=np.interp(p[:,1],[chin_a-.05,chin_a,eye_a[1],top(hs)],[chin_c-.05*(eye_c[1]-chin_c)/(eye_a[1]-chin_a),chin_c,eye_c[1],top(hc)])
        up_=S((p[:,1]-eye_a[1])/.05); kxh=xc/xa; kxf=eye_c[0]/eye_a[0]; kx_=(kxf*(1-up_)+kxh*up_)*front+kxh*(1-front)
        out=np.zeros_like(p); out[:,0]=p[:,0]*kx_; out[:,1]=yf*front+yb*(1-front); out[:,2]=(p[:,2]-ca)/ha*hc2+cc; return out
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
    print('あご・目・頭頂 大人',np.round(CH[0][:3],3),'子ども',np.round(np.array(CH[0][3:])-z[:,1].min(),3))
    # ---- 服：体の細部はならして、体操服としてふくらませる（体の細部は書き出さない） ----
    fa_=f; LL=lap(fa_,len(z)); al=lambda a,b:-(z[:,1]-Pz[a][1])/np.linalg.norm(off[b])
    armw=W[:,[IDX[x+s_] for s_ in 'LR' for x in('sh','el','fr','frT','wr')]].sum(1)+W[:,[IDX[f'f{i}{c_}{s_}'] for i in range(5) for c_ in 'ab' for s_ in 'LR']].sum(1)
    legw=W[:,[IDX[x+s_] for s_ in 'LR' for x in('hp','hpT','kn','an','to')]].sum(1); hdw=W[:,IDX['head']]; isarm=armw+W[:,IDX['shTL']]+W[:,IDX['shTR']]>.5; isleg=legw>.5
    isT=~isarm&~isleg&(hdw<.5); rel=z-Pz['head']
    # 境目を表す値（0の所が縁）。正の側がその服
    s_sleeve=np.where(isarm,.55-al('shL','elL'),9.); s_short=np.where(isleg,.5-al('hpL','knL'),9.); s_waist=np.where(isT|isleg,Pz['spine'][1]+.012-z[:,1],-9.)
    s_neck=Pz['neck'][1]+.004+.10*(Pz['neck'][2]-z[:,2])*1.5-z[:,1]; s_hair=np.where(hdw>.3,rel[:,1]-np.minimum(.012+1.02*(rel[:,2]-.012),eye_c[1]-Pz['head'][1]+.021+.10*np.abs(rel[:,0])),-9.); s_shoe=np.where(isleg,Pz['anL'][1]+.014-z[:,1],-9.)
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
    ear=(hdw>.3)&(np.abs(rel[:,0])>np.percentile(np.abs(rel[hdw>.9][:,0]),97.0)*.93)&(np.abs(rel[:,1]-(eye_c[1]-Pz['head'][1])+.008)<.034)&(rel[:,2]<eye_c[2]-Pz['head'][2]-.035)
    for _ in range(2): ear=(LL@ear.astype(float)>.34)|ear
    sh2=np.where(ear,-.02,np.clip(s_hair,-.03,.03))
    for _ in range(3): sh2=sh2*.5+(LL@sh2)*.5
    s_hair=np.where(hdw>.3,np.where(ear,np.minimum(sh2,-.002),sh2),-9.)
    def parts_of(S_): return ((isT|isarm)&(S_['sleeve']>=0)&(S_['neck']>=0)&(S_['waist']<=0),(isT|isleg)&(S_['short']>=0)&(S_['waist']>=0),(hdw>.3)&(S_['hair']>=0),isleg&(S_['shoe']>=0))
    vz,vb=z.copy(),v.copy(); S_=dict(sleeve=s_sleeve,short=s_short,waist=s_waist,neck=s_neck,hair=s_hair,shoe=s_shoe); shirt,shorts,hair,shoe=parts_of(S_)
    cloth=(shirt|shorts).astype(float); k=(shirt|shorts|shoe).astype(float)
    for _ in range(3): k=np.minimum(k,LL@k)
    flat=((shirt&isT)|(shorts&isT&(z[:,1]>Pz['spine'][1]-.03))).astype(float)                              # 胴は特に強くならす
    for _ in range(3): flat=np.minimum(flat,LL@flat)
    def dress(X):
        sm=X.copy()
        for _ in range(25): sm=sm*.3+(LL@sm)*.7
        X2=X*(1-k[:,None])+sm*k[:,None]; sm=X2.copy()
        # 胴：高さと向きごとの太さを、なめらかな曲面（向き3次・高さ6分割）に当てはめる。体の細かい凹凸は残らず、太さは変わらない
        m_=(shirt&isT)|(shorts&isT&(z[:,1]>Pz['spine'][1]-.03)); y0_,y1_=X[m_][:,1].min(),X[m_][:,1].max(); zc_=np.median(X[m_][:,2]); th_=np.arctan2(X2[:,0],X2[:,2]-zc_); yy=(X2[:,1]-y0_)/(y1_-y0_); r_=np.hypot(X2[:,0],X2[:,2]-zc_)
        hat=np.stack([(lambda u:np.where(u<.5,.75-u*u,np.where(u<1.5,.5*(1.5-u)**2,0)))(np.abs(yy*4-i+.0)) for i in range(-1,6)],1); four=np.stack([np.cos(n*th_) for n in range(4)],1); Bm=(hat[:,:,None]*four[:,None,:]).reshape(len(X),-1)
        co=np.linalg.lstsq(np.r_[Bm[m_],np.eye(Bm.shape[1])*.3],np.r_[r_[m_],np.zeros(Bm.shape[1])],rcond=None)[0]; r2=Bm@co
        f2=flat.copy()
        for _ in range(8): f2=f2*.3+(LL@f2)*.7
        f2*=flat; q=r_+(r2-r_)*f2; sm=X2.copy(); sm[:,0]=np.sin(th_)*q; sm[:,2]=np.cos(th_)*q+zc_
        for _ in range(8): sm=sm*(1-.6*f2[:,None])+(LL@sm)*.6*f2[:,None]
        n1=normals(sm,f); amt=cloth*.008+flat*.004+shoe*.007+hair*.010
        for _ in range(2): amt=amt*.5+(LL@amt)*.5
        return sm+n1*amt[:,None]
    zz=dress(vz); vbd=dress(vb); h0=hair.copy(); hair=np.zeros_like(hair); h1=dress(v); zshell=zero_pose(h1,W,P,R,Pz2); hair=h0   # zshell：骨や筋肉を見る時の透ける皮膚（髪の厚みなし）
    s_sleeve=np.where(isarm,.55+(zz[:,1]-Pz['shL'][1])/np.linalg.norm(off['elL']),9.); s_short=np.where(isleg,.5+(zz[:,1]-Pz['hpL'][1])/np.linalg.norm(off['knL']),9.); s_waist=np.where(isT|isleg,Pz['spine'][1]+.012-zz[:,1],-9.); s_shoe=np.where(isleg,Pz['anL'][1]+.014-zz[:,1],-9.)
    s_neck=Pz['neck'][1]+.004+.15*(Pz['neck'][2]-zz[:,2])-zz[:,1]; W=W.copy()
    for nme,sv,lim in(('sleeve',s_sleeve,.5),('short',s_short,.5),('waist',s_waist,.1),('neck',s_neck,.1),('hair',s_hair,.1),('shoe',s_shoe,.1)): (zz,vbd,W),S_[nme]=snap([zz,vbd,W],sv,f,lim)
    shirt,shorts,hair,shoe=parts_of(S_)
    fm=lambda q,all_=True:(q[f].all(1))
    fcol=np.zeros(len(f),int); fcol[fm(shirt)]=1; fcol[fm(shorts)]=2; fcol[fm(hair)]=3; fcol[fm(shoe)]=4
    # ---- 骨 ----
    def side(n): return n.startswith('Left') or ' left ' in n
    sk_parts=[]   # (種類, 名前, 頂点, 面, 重み)
    bone_pts={}
    def add(kind,name,V,F,w,tri,mir,col=0):
        col=np.broadcast_to(np.asarray(col),(len(V),)).astype(int)
        if len(F)>tri: V2,F2=fs.simplify(V.astype('f4'),F.astype('i4'),target_count=tri,agg=3); q_=cKDTree(V).query(V2)[1]; w=w[q_]; col=col[q_]; V,F=V2.astype(float),F2.astype(int)
        sk_parts.append((kind,name,V,F,w,col))
        if mir:
            w2=np.zeros_like(w)
            for n,i in IDX.items(): w2[:,IDX[n[:-1]+'R'] if n.endswith('L') else IDX[n]]+=w[:,i]
            sk_parts.append((kind,name.replace('Left','Right').replace('left','right'),V*[-1,1,1],F[:,::-1],w2,col))
    one=lambda j,n:np.tile(np.eye(len(NAMES))[IDX[j]],(n,1))
    for j,L in bones_of().items():
        for n in L:
            if n not in A.by: continue
            V,F=A.get(n); bc=0 if 'tooth' not in n else 3
            if 'disk' in n or 'costal' in n: bc=1
            if n in PHYSIS: V,F,bc=split_physis(A,n,V,F,Pa)
            bone_pts.setdefault(j,[]).append(V); w=one(j,len(V))
            if n=='Left patella': w=one('knL',len(V))*.5+one('hpL',len(V))*.5; VV=(M['hpL'](V)+M['knL'](V))/2
            elif 'rib' in n or 'costal' in n: VV=M['chest'](V)
            else: VV=M[j](V)
            big=dict(pelvis=2600,clL=1800,head=2600,spine=650,spine2=600,chest=600,neck=600,wrL=300,anL=450,toL=160).get(j,99999)
            if 'rib' in n or 'costal' in n: big=420
            if 'tooth' in n or 'disk' in n: big=150
            if 'phalanx' in n: big=160
            add('bone',n,VV,F,w,big,side(n),bc)
    tree={j:cKDTree(np.concatenate(q)) for j,q in bone_pts.items()}; tree['frL']=cKDTree(np.concatenate(bone_pts['frL']))
    FLAT={'大殿筋','中殿筋','大胸筋','僧帽筋','棘下筋','菱形筋','外腹斜筋','前鋸筋','腸骨筋','三角筋','大内転筋'}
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
        tn=np.ones(len(V)) if '腱' in ja else np.zeros(len(V)) if ja in FLAT else tendon(V)
        if ja in('浅指屈筋','総指伸筋','長趾伸筋','長腓骨筋','前脛骨筋','橈側手根屈筋','尺側手根伸筋'): tn=np.maximum(tn,S((ww[:,[IDX[x] for x in js[1:] if x[:2] in('wr','an','to') or x[0]=='f' and x[1].isdigit()]].sum(1)-.05)/.3))
        add('muscle',ja,VV,F,ww,1100,True,np.round(tn*4).astype(int))
    # ---- 元のデータに無い筋を作図で補う：広背筋・腹直筋（付く場所は解剖学の記載どおり、形は皮膚のすぐ内側に沿わせた板） ----
    ixT=np.where(W[:,[IDX[x] for x in('pelvis','spine','spine2','chest','clL','clR','shTL','hpTL')]].sum(1)>.6)[0]; tT=cKDTree(z[ixT]); nT=normals(z,f)
    def under(q,depth): d,i=tT.query(q,k=6); w_=1/(d+.002)**2; w_/=w_.sum(-1,keepdims=True); i=ixT[i]; n_=-(nT[i]*w_[:,None]).sum(0); n_=nrm(n_); c_=(z[i]*w_[:,None]).sum(0); q=q+n_*(depth-(q-c_)@n_); return q,n_
    yj=[Pz[j][1] for j in J[:5]]
    def wtrunk(y):  # 高さから、背骨のどの節に付いて動くか
        w_=np.zeros(len(NAMES)); t=[S((y-yj[i])/.05+.5) for i in(1,2,3)]; w_[IDX['pelvis']]=1-t[0]; w_[IDX['spine']]=t[0]*(1-t[1]); w_[IDX['spine2']]=t[0]*t[1]*(1-t[2]); w_[IDX['chest']]=t[0]*t[1]*t[2]; return w_/w_.sum()
    env=np.concatenate([p_[2] for p_ in sk_parts if (p_[0]=='bone' and any(x in p_[1] for x in('rib','vertebra','scapula','hip bone','Sacrum'))) or p_[1] in('最長筋','腸肋筋','棘下筋','大円筋','前鋸筋','外腹斜筋')])
    def onbody(q,cap):   # 皮膚から内へ入り、骨や筋の面に触れる深さ
        q0,n_=under(q,0.); r_=env-q0; dp=r_@n_; lat=np.linalg.norm(r_-dp[:,None]*n_,axis=1); k_=(lat<.011)&(dp>-.002)&(dp<.05); d_=np.percentile(dp[k_],4)-.0045 if k_.sum()>3 else .007; return q0+n_*np.clip(d_,.0035,cap),n_
    sh_=Pz['shL']; zb=z[ixT]; back=lambda x,y:zb[(np.abs(zb[:,1]-y)<.02)&(np.abs(zb[:,0]-x)<.02)][:,2].min()
    hbL=next(p_[2] for p_ in sk_parts if p_[1]=='Left hip bone')
    def crest(x): k_=hbL[(np.abs(hbL[:,0]-x)<.006)&(hbL[:,2]<np.median(hbL[:,2]))]; q_=k_[k_[:,1].argmax()]; return np.array([x,q_[1]+.003,back(x,q_[1])])
    org=[np.array([.004,y,back(0,y)]) for y in np.linspace(yj[3]+.005,yj[1]-.01,11)]+[crest(x) for x in(.030,.042,.054,.066)]
    ins=sh_+np.array([-.010,-.034,.006]); rows,ww=[],[]
    for u,o in enumerate(org):
        fu=u/(len(org)-1); via=np.array([sh_[0]*.86,sh_[1]-.052-.022*fu,back(.07,sh_[1]-.06)+.018+.012*fu]); e_=ins+np.array([0,.007-.014*fu,0]); r=[];
        for v_ in np.linspace(0,1,17):
            q=(1-v_)**2*o+2*v_*(1-v_)*(via*1.0+(via-(o+e_)/2)*.55)+v_**2*e_; h=S((v_-.62)/.3); q1,n_=onbody(q,.022); r.append((q1*(1-h)+q*h,n_)); ww.append((wtrunk(q[1]),S((v_-.45)/.5)))
        rows.append(r)
    G=np.array([[q_[0] for q_ in r_] for r_ in rows])
    for _ in range(6): H_=G.copy(); H_[1:-1]+=.5*(G[:-2]+G[2:]-2*G[1:-1])*.5; H_[:,1:-1]+=.5*(G[:,:-2]+G[:,2:]-2*G[:,1:-1])*.5; H_[:,-1]=G[:,-1]; G=H_
    rows=[[(G[i_,j_],rows[i_][j_][1]) for j_ in range(G.shape[1])] for i_ in range(G.shape[0])]
    V,F=sheet(rows,.0045); wl=np.array([a_*(1-b_)+np.eye(len(NAMES))[IDX['shL']]*b_ for a_,b_ in ww]); ap=np.array([[S((.34*S((u_-4)/8)-v_)/.10+.5) for v_ in np.linspace(0,1,17)] for u_ in range(len(org))]).ravel(); add('muscle','広背筋（作図）',V,F,np.r_[wl,wl],9999,True,np.round(np.r_[ap,ap]*4).astype(int))
    rows,ww=[],[]; yt,yb_=Pz['chest'][1]+.008,Pz['pelvis'][1]+.004
    hb=next(p_[2] for p_ in sk_parts if p_[1]=='Left hip bone'); pu=hb[np.abs(hb[:,0])<.022]; pu=pu[pu[:,2]>pu[:,2].max()-.010]; puy,puz=pu[:,1].max()-.004,pu[:,2].max()+.001; yb_=puy   # 下端は恥骨の上の縁の前
    for x0 in np.linspace(.0035,1,9):
        r=[]
        for v_ in np.linspace(0,1,25): y=yb_+(yt-yb_)*v_; wd=.018+.020*S(v_*1.6); q=np.array([.003+(wd-.003)*(x0 if x0<1 else 1),y,0]); fr=zb[(np.abs(zb[:,1]-y)<.02)&(np.abs(zb[:,0]-q[0])<.015)][:,2].max(); q[2]=fr; q1,n_=under(q,.0055); h=1-S(v_/.45); q1[2]=q1[2]*(1-h)+min(q1[2],puz+.004)*h; r.append((q1,n_)); ww.append(wtrunk(y))
        rows.append(r)
    V,F=sheet(rows,.005); wl=np.array(ww); add('muscle','腹直筋（作図）',V,F,np.r_[wl,wl],9999,True)
    r1=rows[0]; c0=np.array([q_[0]*[0,1,1] for q_ in r1]); nn_=np.array([0,0,-1.]); V,F=sheet([[(q_+[dx,0,-.0005],nn_) for q_ in c0] for dx in(-.0062,0,.0062)],.003); wl=np.array(ww[:25]*3); add('muscle','白線（作図）',V,F,np.r_[wl,wl],9999,False,4)
    # ---- 皮膚からはみ出す分を測り、内側へ寄せる ----
    # 比べる皮膚は、その部品とつながる体節のものだけにする（気をつけの姿勢では手が太ももに触れているため）
    # ---- 皮膚からはみ出た分を内へ寄せる。腕と胴が重ならない「腕を開いた姿勢」で、皮膚の面までの距離を測る ----
    comp0=max(trimesh.graph.connected_components(np.r_[f[:,[0,1]],f[:,[1,2]]],nodes=np.arange(len(z))),key=len); ok=np.zeros(len(z),bool); ok[comp0]=True
    skin_f=f[ok[f].all(1)&~info['cavity']]; dist=Surface(h1,skin_f); rep={}
    def topose(w):   # 気をつけ→開いた姿勢（頂点ごとの行列）
        A_=np.einsum('nj,jab->nab',w,np.stack([R[n] for n in NAMES])); b_=w@np.stack([P[n]-R[n]@Pz2[n] for n in NAMES]); return A_,b_
    for i,(kind,name,V,F,w,col) in enumerate(sk_parts):
        A_,b_=topose(w); X=np.einsum('nab,nb->na',A_,V)+b_; X0=X.copy(); s0,_=dist(X); cap_=(.008 if w[:,[IDX[x+s_] for x in('an','to') for s_ in 'LR']].sum()>.5*len(w) else .004) if kind=='bone' else .012; gap=.0025 if kind=='bone' else .0012
        LP=lap(F,len(V))
        for _ in range(5):
            s1,n1=dist(X); m=s1>-gap
            if not m.any(): break
            dv=X-n1*(np.clip(s1+gap,0,.02)*m)[:,None]-X0
            dv=np.where(m[:,None],dv,dv*.5+(LP@dv)*.5); ln_=np.linalg.norm(dv,axis=1,keepdims=True); X=X0+dv*np.minimum(1,cap_/np.maximum(ln_,1e-9))
        s2,_=dist(X); rep.setdefault(kind,[]).append((name,float((s0>.001).mean()),float(s0.max()*1000),float((s2>.001).mean()),float(s2.max()*1000),float(np.linalg.norm(X-X0,axis=1).mean()*1000)))
        sk_parts[i]=(kind,name,np.linalg.solve(A_,(X-b_)[:,:,None])[:,:,0],F,w,col)
    for k,L in rep.items(): print(k,'はみ出し 前 %.1f%% → 後 %.1f%%（動かした量 平均%.1fmm）'%(100*np.mean([a[1] for a in L]),100*np.mean([a[3] for a in L]),np.mean([a[5] for a in L])),'残り',[(a[0],round(a[3]*100),round(a[4],1)) for a in sorted(L,key=lambda a:-a[4])[:14:2]])
    # 目玉・口の中など、表から見えない部品を落とす
    comp=trimesh.graph.connected_components(f[:,[0,1]].tolist()+f[:,[1,2]].tolist(),nodes=np.arange(len(z))); comp=sorted(comp,key=len,reverse=True); print('皮膚の部品',[len(c) for c in comp][:6])
    data=dict(z=z,zz=zz,vb=vbd,P=P,R=R,f=f,W=W,fcol=fcol,limbs=(armw+W[:,IDX['shTL']]+W[:,IDX['shTR']],legw),off=off,Pz=Pz2,dz=dz,parts=sk_parts,info=info,rep=rep,zshell=zshell,comp=[np.array(c) for c in comp]); 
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
    main_c=d['comp'][0]; eyes=[c for c in d['comp'][1:] if len(c)==72]; keep=np.zeros(len(z),bool); keep[main_c]=True; cav=d['info']['cavity']; f=f.copy(); f0=f; f=f[~cav]; fcol=fcol[~cav]
    def sub(V,mask,F,*rest): ix=np.where(mask)[0]; m=-np.ones(len(V),int); m[ix]=np.arange(len(ix)); F2=F[mask[F].all(1)]; return V[ix],m[F2],*[r[ix] for r in rest]
    V,F,w,zb,vb,zsh=sub(zz,keep,f,W,z,d['vb'],d['zshell']); fc=fcol[keep[f].all(1)]
    from scipy.spatial import cKDTree as KT
    # 面ごとに色を決め、色の境目で頂点を分ける（境目をはっきりさせる）
    # 法線は色で分ける前の面でならす
    enc=lambda n:np.round(n*127).astype('i1').view('u1')
    nn=normals(V,F); key=F*16+fc[:,None]; u,inv=np.unique(key.ravel(),return_inverse=True)
    ref=dict(skin=pack(tf2(V[u//16]),inv.reshape(-1,3),w[u//16],c=u%16,nr=enc(nn[u//16])))
    ref['shell']=pack(tf2(zsh),F,w)
    ev=np.concatenate([z[c_] for c_ in eyes]); mp=-np.ones(len(z),int); mp[np.concatenate(eyes)]=np.arange(len(ev)); ef=f0[(mp[f0]>=0).all(1)]
    ec=np.concatenate([(z[c_][:,2]>z[c_][:,2].max()-.0035).astype(int) for c_ in eyes]); ref['eyes']=pack(tf2(ev),mp[ef],np.concatenate([W[c_] for c_ in eyes]),c=ec)
    for kind in('bone','muscle'):
        V_,F_,w_,g,cc,n,lst=[],[],[],[],[],0,[]
        for kd,name,a,b,ww,cl in d['parts']:
            if kd!=kind: continue
            V_.append(a);F_.append(b+n);w_.append(ww);cc.append(cl+(0 if kind=='bone' else 5*(len(lst)//2%3)));g.append(np.full(len(a),len(lst)%256));n+=len(a);lst.append([name,len(a)])
        ref[kind]=pack(tf2(np.concatenate(V_)),np.concatenate(F_),np.concatenate(w_),c=np.concatenate(cc)); ref[kind]['parts']=lst
    # ---- 実用版：形だけを残して面を減らす。色は今のドール型の約束（右＝濃い・左＝明るい・腕の裏・手のひら＝肌色） ----
    # 腕を開いた姿勢で減らす（気をつけの姿勢だと、手と太ももの面がくっつく）
    import pyfqmr
    LV=lap(F,len(vb)); g0=lambda *b_:w[:,idx(*b_)].sum(1); soft=np.clip(g0('head')*1.2,0,1)*.9+np.clip(g0('anL','anR','toL','toR'),0,1)*.9; sm=vb.copy()
    for _ in range(14): sm=sm*(1-.5*soft[:,None])+(LV@sm)*.5*soft[:,None]     # 顔・耳・足の指の細部は捨てる
    vb0=vb; vb=sm+normals(sm,F)*(.0015*soft)[:,None]
    half=(vb0[F][:,:,0]>-1e-5).all(1); hv=np.unique(F[half]); mp2=-np.ones(len(vb),int); mp2[hv]=np.arange(len(hv)); ms=pyfqmr.Simplify(); ms.setMesh(vb[hv],mp2[F[half]]); ms.simplify_mesh(target_count=1600,aggressiveness=4,preserve_border=False,verbose=False)
    Qh,Fh,_=ms.getMesh(); Qh=np.asarray(Qh,float); Fh=np.asarray(Fh,int); e_=np.sort(np.concatenate([Fh[:,[0,1]],Fh[:,[1,2]],Fh[:,[2,0]]]),1); ue,ct=np.unique(e_,axis=0,return_counts=True); bd=np.unique(ue[ct==1]); bd=bd[np.abs(Qh[bd,0])<.02]; Qh[bd,0]=0
    nb=np.setdiff1d(np.arange(len(Qh)),bd); mir=np.arange(len(Qh)); mir[nb]=len(Qh)+np.arange(len(nb)); Q=np.r_[Qh,Qh[nb]*[-1,1,1]]; Fs=np.r_[Fh,mir[Fh][:,::-1]]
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
            pass
            sg=1 if s_=='L' else -1; Zq=zero_pose(Q,ws,d['P'],d['R'],d['Pz']); inj=g(*[x+s_ for x in js_],*(ALLF(s_) if nme=='arm' else []))>.02
            sv=(-((Q-d['P']['sh'+s_])@d['R']['sh'+s_])[:,1]-.012) if nme=='arm' else (Pz['hp'+s_][1]-.012+.62*(Zq[:,0]*sg-Pz['hpL'][0])-Zq[:,1])
            sv=np.where(inj,sv*12,-9.); Q,ws,sv=snapq(Q,ws,sv,Fs); LIMB[nme+s_]=sv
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
    a,b_=Surface(vb0,F),Surface(Q,Fs,6); uq=np.unique(F); d1=np.zeros(len(vb0)); d1[uq]=np.abs(b_(vb0[uq])[0])*1000; d2=np.abs(a(Q)[0])*1000; dist=np.r_[d1[uq],d2]
    by=w.argmax(1); print('実用版の差 体節別 平均/95%', {NAMES[j]:(float(round(d1[by==j].mean(),1)),float(round(np.percentile(d1[by==j],95),1))) for j in np.unique(by) if (by==j).sum()>20 and NAMES[j][-1]!='R'}); im=d1.argmax(); print('最大',d1.max().round(1),NAMES[by[im]],vb0[im].round(3))
    hc=V[w[:,IDX['head']]>.5]; rng=np.random.default_rng(0)
    meta=dict(names=NAMES,parent=[IDX[p] if p else -1 for _,p in TREE],joints=joints,realHeight=HEIGHT_M,scale=float(k),
      headC=[round(float(x),4) for x in ((tf2(hc).max(0)+tf2(hc).min(0))/2-tf2(Pz['head'][None])[0])],headR=[round(float(x),4) for x in np.ptp(tf2(hc),axis=0)/2],
      handTip=[round(float(x*k),4) for x in (Pz['f2bL']-Pz['wrL'])], footFront=float((z[W[:,IDX['toL']]>.3][:,2].max()-Pz['anL'][2])*k))
    rep=dict(real={k_:round(x,3) for k_,x in d['info'].items() if k_!='cavity'},shape_mm=dict(mean=round(float(dist.mean()),2),p95=round(float(np.percentile(dist,95)),2),max=round(float(dist.max()),2)),
      triangles=dict(reference_skin=len(F),reference_bone=ref['bone']['t'],reference_muscle=ref['muscle']['t'],practical=len(Fs)),
      outside_pct={k_:round(float(np.mean([a_[3] for a_ in L])*100),2) for k_,L in d['rep'].items()})
    head='// 生成物：tools/child/build.py で作る。直接直さない。出典と利用条件は docs/child-model.md（Anny: Apache 2.0 / BodyParts3D: CC BY 4.0, DBCLS）\n'
    js=lambda n,o:(OUT/n).write_text(head+o+'\n',encoding='utf-8'); J=lambda o:json.dumps(o,ensure_ascii=False,separators=(',',':'))
    js('practical.js','window.CHILD9='+J(dict(meta=meta,use=use))+';'); js('reference.js','window.CHILD9_REF='+J(ref)+';')
    (OUT/'report.json').write_text(json.dumps(rep,ensure_ascii=False,indent=1),encoding='utf-8'); print(json.dumps(rep,ensure_ascii=False)); print(meta['joints'],meta['headC'],meta['headR'])
if __name__=='__main__': emit(main(sys.argv[1]))
