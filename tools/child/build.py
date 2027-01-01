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

def crotch(W,v,f,P):
    """股の真ん中の帯が骨盤に残って、しゃがんだ時に突き出るのを防ぐ：股の下面のまわりだけ、重みを面に沿ってならす"""
    hy=P['hpL'][1]; c=np.abs(v[:,0])<.012; low=v[c&(v[:,1]>hy-.15)&(v[:,1]<hy+.02)]; y0=low[:,1].min(); m=S((.055-np.abs(v[:,0]))/.03)*S((y0+.055-v[:,1])/.035)*(v[:,1]>y0-.05); LP=lap(f,len(v)); W=W.copy()
    for _ in range(60): W=W+((LP@W)-W)*.7*m[:,None]
    return W/W.sum(1,keepdims=True)

def EYE(z,f):
    """本人の左の目玉の中心"""
    comp=trimesh.graph.connected_components(np.r_[f[:,[0,1]],f[:,[1,2]]],nodes=np.arange(len(z))); e=[z[c] for c in comp if len(c)==72]; c=[(a.min(0)+a.max(0))/2 for a in e]; return max(c,key=lambda q:q[0])

def cut(F,sv,arrs,mask=None,eps=.05):
    """頂点の値 sv が0になる線で三角形を切る。arrs は頂点ごとの値（新しい頂点では間の値にする）。線の両側の面は頂点を共有するのですき間ができない"""
    sv=sv.copy(); E=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); a,b=sv[E[:,0]],sv[E[:,1]]; x=(a*b<0); t=np.abs(a)/(np.abs(a)+np.abs(b)+1e-12); sv[E[x&(t<eps)][:,0]]=0; sv[E[x&(t>1-eps)][:,1]]=0
    G=F if mask is None else F[mask]; E=np.unique(np.sort(np.concatenate([G[:,[0,1]],G[:,[1,2]],G[:,[2,0]]]),1),axis=0); E=E[sv[E[:,0]]*sv[E[:,1]]<0]; n=len(sv); new={(i,j):n+k for k,(i,j) in enumerate(E)}
    t=(np.abs(sv[E[:,0]])/(np.abs(sv[E[:,0]])+np.abs(sv[E[:,1]]))); ext=lambda A:np.concatenate([A,A[E[:,0]]*(1-t if A.ndim==1 else (1-t)[:,None])+A[E[:,1]]*(t if A.ndim==1 else t[:,None])])
    out=[]; src=[]; get=lambda i,j:new.get((min(i,j),max(i,j)))
    hit=np.isin(F,np.unique(E)).sum(1)>=2 if len(E) else np.zeros(len(F),bool)
    for fi in np.where(hit)[0]:
        p=F[fi]; m=[get(p[0],p[1]),get(p[1],p[2]),get(p[2],p[0])]; k=sum(q is not None for q in m)
        if k==0: hit[fi]=False; continue
        if k==1:
            r=next(i for i in range(3) if m[i] is not None); a,b,c=p[r],p[(r+1)%3],p[(r+2)%3]; T_=[[a,m[r],c],[m[r],b,c]]
        else:
            r=next(i for i in range(3) if m[i] is None); a,b,c=p[r],p[(r+1)%3],p[(r+2)%3]; u,v=m[(r+1)%3],m[(r+2)%3]; T_=[[u,c,v],[a,b,u],[a,u,v]]
        out+=T_; src+=[fi]*len(T_)
    F2=np.concatenate([F[~hit],np.array(out,int).reshape(-1,3)]); return F2,[ext(A) for A in arrs],np.concatenate([np.where(~hit)[0],np.array(src,int)])

def fill(F,arrs,ok=lambda loop:True):
    """面の穴を、穴の中心の点と縁を結んでふさぐ。返り値の最後は足した面の数"""
    de={(a,b) for t in F.tolist() for a,b in((t[0],t[1]),(t[1],t[2]),(t[2],t[0]))}; nx={a:b for a,b in de if (b,a) not in de}; add=[]
    while nx:
        st=next(iter(nx)); cu=nx.pop(st); lp=[st]
        while cu!=st and cu in nx: lp.append(cu); cu=nx.pop(cu)
        if 3<=len(lp)<80 and ok(lp): c=len(arrs[0]); arrs=[np.r_[A,A[lp].mean(0)[None]] for A in arrs]; add+=[[lp[(i+1)%len(lp)],lp[i],c] for i in range(len(lp))]
    return np.r_[F,np.array(add,int).reshape(-1,3)],arrs,len(add)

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
    v,f,B,lab,vi,vw,info=generate(); B=fix_joints(B,Pa); P,R=frames(B); W=fix_weights(weights(lab,vi,vw,len(v)),v,P,R); W=crotch(W,v,f,P)
    off,Pz=zero_positions(P,R); z=zero_pose(v,W,P,R,Pz)
    # ---- 大人→子どもの対応（気をつけの姿勢の座標へ） ----
    sk=A.get('Skin')[0]; main_j=np.array(W.argmax(1)); nm=lambda *a:np.isin(main_j,[IDX[x] for x in a])
    segs=[('shL','elL'),('frL','wrL'),('hpL','knL'),('knL','anL'),('pelvis','spine2'),('spine2','neck')]
    def dseg(p,a,b): u=np.clip(((p-a)@(b-a))/((b-a)@(b-a)),0,1); return np.linalg.norm(p-a-u[:,None]*(b-a),axis=1)
    scale={'pelvis':.55,'spine2':.55}; D=np.stack([dseg(sk,Pa[a],Pa[b])*scale.get(a,1) for a,b in segs],1); who=D.argmin(1); who[(sk[:,0]<0)&(who<4)]=9   # 手足の断面は左側だけで測る
    limb={}
    for i,(a,b,kids,lo,hi) in enumerate([('shL','elL',('shL','shTL'),.35,.92),('frL','wrL',('frL','frTL','elL'),.1,.9),('hpL','knL',('hpL','hpTL'),.3,.92),('knL','anL',('knL',),.08,.9)]):
        La=np.linalg.norm(Pa[a]-Pa[b]); Lc=np.linalg.norm(Pz[a]-Pz[b]); ts=np.linspace(lo,hi,8)
        sa=section(((sk-Pa[a])@Ra[a])[who==i],La,ts); sc=section((z-Pz[a])[nm(*kids)],Lc,ts); limb[a]=(La,Lc,ts,np.stack([np.polyval(np.polyfit(ts,sa[:,i],2),ts) for i in range(4)],1),np.stack([np.polyval(np.polyfit(ts,sc[:,i],2),ts) for i in range(4)],1))
    limb['elL']=limb['frL']
    def mlimb(a,p):
        La,Lc,ts,sa,sc=limb[a]; q=(p-Pa[a])@Ra[a]; t=-q[:,1]/La; A_=np.stack([np.interp(t,ts,sa[:,i]) for i in range(4)],1); C_=np.stack([np.interp(t,ts,sc[:,i]) for i in range(4)],1)
        # 関節の中心（t=0,1）は軸の上に残す：端では中心のずれを使わない
        e=np.sin(np.pi*np.clip(t,0,1))*(.5 if a in('shL','elL','frL') else 1); k=C_[:,2:]/A_[:,2:]; xz=q[:,[0,2]]*k+((C_[:,:2]-A_[:,:2]*k)*e[:,None])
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
    M={j:mtorso for j in('pelvis','spine','spine2','chest','neck')}; M['head']=mhead; M['clL']=M['scL']=mcl
    for a in('shL','elL','frL','hpL','knL'): M[a]=(lambda a:lambda p:mlimb(a,p))(a)
    M['wrL']=msim('wrL',Pa['f2aL']-Pa['wrL'],Pz['f2aL']-Pz['wrL'])
    for i in range(5):
        a,b=f'f{i}aL',f'f{i}bL'; L=Pz[b]-Pz[a]; M[a]=msim(a,Pa[b]-Pa[a],L); fc=z[nm(b)]; tl=np.array([0,Pz[b][1]-fc[:,1].min()-.004,0]); M[b]=msim(b,tip[i]-Pa[b],tl)
    fa=((sk[sk[:,1]<Pa['anL'][1]])[:,:]); fa=(fa[fa[:,0]>0]-Pa['anL'])@Ra['anL']; fc=z[nm('anL','toL')&(z[:,1]<Pz['anL'][1])]-Pz['anL']; lo_a,hi_a,lo_c,hi_c=fa.min(0),fa.max(0),fc.min(0),fc.max(0); ks=(hi_c-lo_c)/(hi_a-lo_a); ks[1]=lo_c[1]/lo_a[1]
    M['anL']=M['toL']=lambda p:(((p-Pa['anL'])@Ra['anL'])*ks+np.array([(lo_c[0]-lo_a[0]*ks[0]),0,lo_c[2]-lo_a[2]*ks[2]])*S(-((p-Pa['anL'])@Ra['anL'])[:,1]/.04)[:,None])+Pz['anL']
    # 足の指：1本ずつ、付け根の関節と指先を子どもの指の筒の中心に合わせる。中足骨は根もとから先へ少しずつずらして指につなぐ
    foot0=M['anL']; raw=np.zeros((len(v),5)); Li=list(lab)
    for i in range(5): ids=[Li.index(q) for q in Li if q.startswith(f'toe{i+1}-') and q.endswith('.L')]; raw[:,i]=np.where(np.isin(vi,ids),vw,0).sum(1)
    TOE=['big','second','third','fourth','little']; fr=Ra['anL']; tc=[]
    for i,t_ in enumerate(TOE):
        mt=A.get(f'Left {ORD[i].lower()} metatarsal bone')[0]; lz=(mt-Pa['anL'])@fr; hi_,lo_=lz[:,2].max(),lz[:,2].min(); ca_=(mt[lz[:,2]>hi_-.008]).mean(0); ba_=(mt[lz[:,2]<lo_+.010]).mean(0)
        dp_=A.get(f'Distal phalanx of left {t_} toe')[0]; ta_=dp_[((dp_-Pa['anL'])@fr)[:,2].argsort()[-8:]].mean(0)
        q=z[raw[:,i]>.6]; z1=q[:,2].max(); mid=lambda y_:q[np.abs(q[:,2]-y_)<.006].mean(0)
        tip_=mid(z1-.009); tip_=np.array([tip_[0],tip_[1]+.001,z1-.0045]); jt=(B[f'toe{i+1}-1.L']-P['anL'])@R['anL']+Pz['anL']
        m0=q[q[:,2]<q[:,2].min()+.010].mean(0); cc_=np.array([jt[0]*.5+m0[0]*.5,m0[1]+.0015,jt[2]-.004]); tc.append((ca_,ba_,ta_,cc_,tip_))
    def toe1(i,p): ca_,ba_,ta_,cc_,tp=tc[i]; qa=basis3(ta_-ca_); qc=basis3(tp-cc_); k_=np.linalg.norm(tp-cc_)/np.linalg.norm(ta_-ca_); return ((p-ca_)@qa)*[min(k_*1.0,.72),min(k_*1.0,.72),k_]@qc.T+cc_
    def basis3(d_): d_=nrm(d_); x_=nrm(np.cross([0,1.,0],d_)); return np.stack([x_,np.cross(d_,x_),d_],1)
    def mt1(i,p): ca_,ba_,ta_,cc_,tp=tc[i]; u_=(ca_-ba_); t_=S(((p-ba_)@u_)/(u_@u_)); return foot0(p)+t_[:,None]*(cc_-foot0(ca_[None])[0])
    def toew(p,a_,b_): d_=np.stack([dseg(p,tc[i][a_],tc[i][b_]) for i in range(5)],1); w_=1/(d_+.002)**4; return w_/w_.sum(1,keepdims=True)
    M['toL']=lambda p:sum(toew(p,0,2)[:,[i]]*toe1(i,p) for i in range(5)); M['anL']=lambda p:sum(toew(p,1,0)[:,[i]]*mt1(i,p) for i in range(5))
    FOOTB={f'{q} phalanx of left {t_} toe':(toe1,i) for i,t_ in enumerate(TOE) for q in('Proximal','Middle','Distal')}; FOOTB.update({f'Left {ORD[i].lower()} metatarsal bone':(mt1,i) for i in range(5)})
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
    ear=(hdw>.3)&(np.abs(rel[:,0])>.045)&(((z[:,2]-eye_c[2]+.0681)/.0170)**2+((z[:,1]-eye_c[1]+.0184)/.0240)**2<1)   # 耳：横から見た楕円（耳の穴の奥も含む。目からの位置、身長1.6の座標）
    sh2=np.where(ear,-.02,np.clip(s_hair,-.03,.03))
    for _ in range(3): sh2=sh2*.5+(LL@sh2)*.5
    s_hair=np.where(hdw>.3,np.where(ear,np.minimum(sh2,-.002),sh2),-9.)
    def parts_of(S_): return ((isT|isarm)&(S_['sleeve']>=0)&(S_['neck']>=0)&(S_['waist']<=0),(isT|isleg)&(S_['short']>=0)&(S_['waist']>=0),(hdw>.3)&(S_['hair']>=0),isleg&(S_['shoe']>=0))
    vz,vb=z.copy(),v.copy(); S_=dict(sleeve=s_sleeve,short=s_short,waist=s_waist,neck=s_neck,hair=s_hair,shoe=s_shoe); shirt,shorts,hair,shoe=parts_of(S_)
    cloth=(shirt|shorts).astype(float); k=(shirt|shorts|shoe).astype(float)
    for _ in range(3): k=np.minimum(k,LL@k)
    flat=((shirt&isT)|(shorts&isT&(z[:,1]>Pz['spine'][1]-.075))).astype(float)                              # 胴は特に強くならす
    for _ in range(3): flat=np.minimum(flat,LL@flat)
    def dress(X,slim=False):   # slim＝ならすと少しやせる方式。脇と股で面が重ならないので、はみ出しの判定に使う
        sm=X.copy()
        for _ in range(25 if slim else 0): sm=sm*.3+(LL@sm)*.7
        for _ in range(0 if slim else 30): sm=sm+(LL@sm-sm)*.6; sm=sm+(LL@sm-sm)*-.62     # 太さを変えずにならす（縮めて、同じだけ戻す）
        X2=X*(1-k[:,None])+sm*k[:,None]; sm=X2.copy()
        # 胴：高さと向きごとの太さを、なめらかな曲面（向き3次・高さ6分割）に当てはめる。体の細かい凹凸は残らず、太さは変わらない
        m_=(shirt&isT)|(shorts&isT&(z[:,1]>Pz['spine'][1]-.075)); y0_,y1_=X[m_][:,1].min(),X[m_][:,1].max(); zc_=np.median(X[m_][:,2]); th_=np.arctan2(X2[:,0],X2[:,2]-zc_); yy=(X2[:,1]-y0_)/(y1_-y0_); r_=np.hypot(X2[:,0],X2[:,2]-zc_)
        hat=np.stack([(lambda u:np.where(u<.5,.75-u*u,np.where(u<1.5,.5*(1.5-u)**2,0)))(np.abs(yy*4-i+.0)) for i in range(-1,6)],1); four=np.stack([np.cos(n*th_) for n in range(4)],1); Bm=(hat[:,:,None]*four[:,None,:]).reshape(len(X),-1)
        co=np.linalg.lstsq(np.r_[Bm[m_],np.eye(Bm.shape[1])*.3],np.r_[r_[m_],np.zeros(Bm.shape[1])],rcond=None)[0]; r2=Bm@co
        f2=flat.copy()
        for _ in range(8): f2=f2*.3+(LL@f2)*.7
        f2*=flat; q=r_+(r2-r_)*f2; sm=X2.copy(); sm[:,0]=np.sin(th_)*q; sm[:,2]=np.cos(th_)*q+zc_
        for _ in range(8): sm=sm*(1-.6*f2[:,None])+(LL@sm)*.6*f2[:,None]
        n1=normals(sm,f); amt=cloth*.008+flat*.004+shoe*.007+hair*.010
        for _ in range(2): amt=amt*.5+(LL@amt)*.5
        return sm+n1*amt[:,None]
    zz=dress(vz); vbd=dress(vb); h0=hair.copy(); hair=np.zeros_like(hair); h1=dress(v,True); zshell=zero_pose(dress(v),W,P,R,Pz2); hair=h0   # zshell：骨や筋肉を見る時の透ける皮膚（髪の厚みなし）
    s_sleeve=np.where(isarm,.55+(zz[:,1]-Pz['shL'][1])/np.linalg.norm(off['elL']),9.); s_short=np.where(isleg,.5+(zz[:,1]-Pz['hpL'][1])/np.linalg.norm(off['knL']),9.); s_waist=np.where(isT|isleg,Pz['spine'][1]+.012-zz[:,1],-9.); s_shoe=np.where(isleg,Pz['anL'][1]+.014-zz[:,1],-9.)
    s_neck=Pz['neck'][1]+.004+.15*(Pz['neck'][2]-zz[:,2])-zz[:,1]; W=W.copy()
    cloth_f=dict(sleeve=np.clip(s_sleeve,-.3,.3),short=np.clip(s_short,-.3,.3),waist=np.clip(s_waist,-.05,.05),neck=np.clip(s_neck,-.05,.05),hair=np.clip(s_hair,-.03,.03),shoe=np.clip(s_shoe,-.05,.05),arm=armw+W[:,IDX['shTL']]+W[:,IDX['shTR']]-.5,leg=legw-.5,head=hdw-.5)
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
            if 'disk' in n or 'costal' in n or 'cartilage' in n: bc=1
            if n in PHYSIS: V,F,bc=split_physis(A,n,V,F,Pa)
            bone_pts.setdefault(j,[]).append(V); w=one(j,len(V))
            if n=='Left patella': w=one('knL',len(V))*.5+one('hpL',len(V))*.5; VV=(M['hpL'](V)+M['knL'](V))/2
            elif 'rib' in n or 'costal' in n: VV=M['chest'](V)
            elif n in FOOTB: g_,i_=FOOTB[n]; VV=g_(i_,V)
            else: VV=M[j](V)
            if n=='Left clavicle': k_=.9*S((VV[:,0]/Pz['shL'][0]-.55)/.35); w=one('clL',len(V))*(1-k_)[:,None]+one('scL',len(V))*k_[:,None]   # 鎖骨の外の端は肩甲骨について行く
            big=dict(pelvis=2600,clL=1400,scL=1800,head=2600,spine=650,spine2=600,chest=600,neck=600,wrL=300,anL=450,toL=160).get(j,99999)
            if 'rib' in n or 'costal' in n: big=420
            if 'tooth' in n or 'disk' in n: big=150
            if 'phalanx' in n: big=220
            add('bone',n,VV,F,w,big,side(n),bc)
    tree={j:cKDTree(np.concatenate(q)) for j,q in bone_pts.items()}; tree['neck']=cKDTree(np.concatenate([q for q in bone_pts['neck']])); tree['frL']=cKDTree(np.concatenate(bone_pts['frL']))
    ixW=np.where(W[:,[IDX[x] for x in('pelvis','spine','spine2','chest')]].sum(1)>.9)[0]; tW=cKDTree(z[ixW])
    def wskin(q): d_,i=tW.query(q,k=8); w_=1/(d_+.004)**2; r_=(W[ixW[i]]*w_[:,None]).sum(0); return r_/r_.sum()
    FLAT={'大殿筋','中殿筋','大胸筋','僧帽筋','棘下筋','菱形筋','外腹斜筋','前鋸筋','腸骨筋','三角筋','大内転筋'}
    yr0,yr1=Pz['pelvis'][1]+.004,Pz['chest'][1]+.008; rectw=lambda v_:.018+.020*S(v_*1.6)   # 腹直筋の下端・上端の高さと、外のへりの幅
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
        if ja=='外腹斜筋': ww=np.stack([wskin(q) for q in VV])
        tn=np.ones(len(V)) if ja.endswith('腱') or '靱帯' in ja or '腱膜' in ja else np.zeros(len(V)) if ja in FLAT else tendon(V)
        if ja not in SMALL: tn=np.maximum(tn,S((ww[:,[IDX[x] for x in js if x[:2] in('wr','an','to') or x[0]=='f' and x[1].isdigit()]].sum(1)-.05)/.3))   # 手首・足首から先は腱
        if ja=='腸脛靱帯': VV=VV+[.0028,0,0]   # 大腿の外の筋より表に出す
        if ja=='外腹斜筋':
            lat=VV[:,0]-rectw((VV[:,1]-yr0)/(yr1-yr0)); k_=VV[:,2]>Pz['spine'][2]; tn=np.where(k_,1-S((lat-.004-.030*S((Pz['spine'][1]+.01-VV[:,1])/.07))/.012),0); F=F[~((lat[F]<-.003).any(1)&k_[F].all(1))]; u_,i_=np.unique(F,return_inverse=True); VV,ww,tn,F=VV[u_],ww[u_],tn[u_],i_.reshape(-1,3)
        add('muscle',ja,VV,F,ww,2600 if ja=='外肋間筋' else 500 if ja in SMALL else 1100,True,np.round(tn*4).astype(int))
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
    org=[np.array([.004,y,back(0,y)]) for y in np.linspace(yj[3]+.005,yj[1]-.01,11)]+[crest(x) for x in(.030,.044,.058,.072,.084)]
    ins=sh_+np.array([-.010,-.034,.006]); rows,ww=[],[]
    for u,o in enumerate(org):
        fu=u/(len(org)-1); via=np.array([sh_[0]*.86,sh_[1]-.052-.022*fu,back(.07,sh_[1]-.06)+.018+.012*fu]); e_=ins+np.array([0,.007-.014*fu,0]); r=[];
        for v_ in np.linspace(0,1,17):
            q=(1-v_)**2*o+2*v_*(1-v_)*(via*1.0+(via-(o+e_)/2)*.55)+v_**2*e_; h=S((v_-.62)/.3); q1,n_=onbody(q,.022); r.append((q1*(1-h)+q*h,n_)); ww.append((wskin(q1),S((v_-.45)/.5)))
        rows.append(r)
    G=np.array([[q_[0] for q_ in r_] for r_ in rows])
    for _ in range(6): H_=G.copy(); H_[1:-1]+=.5*(G[:-2]+G[2:]-2*G[1:-1])*.5; H_[:,1:-1]+=.5*(G[:,:-2]+G[:,2:]-2*G[:,1:-1])*.5; H_[:,-1]=G[:,-1]; G=H_
    rows=[[(G[i_,j_],rows[i_][j_][1]) for j_ in range(G.shape[1])] for i_ in range(G.shape[0])]
    V,F=sheet(rows,.0045); wl=np.array([a_*(1-b_)+np.eye(len(NAMES))[IDX['shL']]*b_ for a_,b_ in ww]); ap=np.array([[S((.34*S((u_-4)/8)-v_)/.10+.5) for v_ in np.linspace(0,1,17)] for u_ in range(len(org))]).ravel(); add('muscle','広背筋（作図）',V,F,np.r_[wl,wl],9999,True,np.round(np.r_[ap,ap]*4).astype(int))
    rows,ww=[],[]; yt,yb_=Pz['chest'][1]+.008,Pz['pelvis'][1]+.004
    hb=next(p_[2] for p_ in sk_parts if p_[1]=='Left hip bone'); pu=hb[np.abs(hb[:,0])<.022]; pu=pu[pu[:,2]>pu[:,2].max()-.010]; puy,puz=pu[:,1].max()-.004,pu[:,2].max()+.001; yb_=puy   # 下端は恥骨の上の縁の前
    for x0 in np.linspace(.0035,1,9):
        r=[]
        for v_ in np.linspace(0,1,61): y=yb_+(yt-yb_)*v_; wd=rectw(v_); q=np.array([.003+(wd-.003)*(x0 if x0<1 else 1),y,0]); fr=zb[(np.abs(zb[:,1]-y)<.02)&(np.abs(zb[:,0]-q[0])<.015)][:,2].max(); q[2]=fr; q1,n_=under(q,.0055); h=1-S(v_/.45); q1[2]=q1[2]*(1-h)+min(q1[2],puz+.004)*h; r.append((q1,n_)); ww.append(wskin(q1))
        rows.append(r)
    V,F=sheet(rows,.005); wl=np.array(ww); vv=np.tile(np.linspace(0,1,61),len(rows)); ins_=np.max([np.exp(-((vv-c_-.008*np.sin(np.repeat(np.arange(len(rows)),61)*1.1))/.011)**2) for c_ in(.50,.68,.86)],0); ins_=np.maximum(ins_,S((.05-vv)/.04)); add('muscle','腹直筋（作図）',V,F,np.r_[wl,wl],9999,True,np.round(np.r_[ins_,ins_]*4).astype(int))   # 腱画3本（へそ・みぞおち・その間）
    r1=rows[0][::3]; ww=ww[::3]; c0=np.array([q_[0]*[0,1,1] for q_ in r1]); nn_=np.array([0,0,-1.]); V,F=sheet([[(q_+[dx,0,-.0005],nn_) for q_ in c0] for dx in(-.0062,0,.0062)],.003); wl=np.array(ww[:21]*3); add('muscle','白線（作図）',V,F,np.r_[wl,wl],9999,False,4)
    # 咬筋・側頭筋（作図）：元のデータに無い。付く場所（頬骨弓→下顎の角、側頭の骨→弓の下）どおりに、骨の面に沿わせた板
    bp=lambda *k_:np.concatenate([p_[2] for p_ in sk_parts if p_[0]=='bone' and p_[1] in k_]); mn=bp('Mandible'); mn=mn[mn[:,0]>.02]; zy=bp('Left zygomatic bone'); sq=bp('Left temporal bone','Left parietal bone','Frontal bone','Sphenoid bone'); sq=sq[sq[:,0]>0]; hd=np.eye(len(NAMES))[IDX['head']]
    bk_=mn[mn[:,2]<np.percentile(mn[:,2],22)]; con=bk_[bk_[:,1].argmax()]; lo_=mn[mn[:,2]<con[2]+.016]; ang=lo_[lo_[:,1].argmin()]; zl=zy[zy[:,1]<np.percentile(zy[:,1],30)]; zl=zl[zl[:,2].argmin()]; print('あごの関節・角・頬骨の下',con.round(3),ang.round(3),zl.round(3))
    near=lambda P_,y,z_,r_=.007:(lambda q_:q_[:,0].max() if len(q_) else 0)(P_[np.hypot(P_[:,1]-y,P_[:,2]-z_)<r_]); inn=np.array([-1.,0,0]); allh=np.concatenate([mn,zy,sq])
    top_=[zl+[0,.001,.008],np.array([near(allh,con[1]-.002,con[2]+.016),con[1]-.003,con[2]+.014])]; bot_=[ang+[0,.003,.020],np.array([ang[0],ang[1]+.008,con[2]+.006])]; rows=[]
    for u_ in np.linspace(0,1,7):
        a_=top_[0]*(1-u_)+top_[1]*u_; b_=bot_[0]*(1-u_)+bot_[1]*u_; a_[0]=near(allh,a_[1],a_[2],.008)+.0015; b_[0]=near(mn,b_[1],b_[2],.008)+.0015; rows.append([(a_*(1-v_)+b_*v_+[.0035*np.sin(np.pi*v_),0,0],inn) for v_ in np.linspace(0,1,9)])
    V,F=sheet(rows,.004); add('muscle','咬筋（作図）',V,F,np.tile(hd,(len(V),1)),9999,True)
    cz_=np.array([0,con[1]+.006,con[2]+.018]); rows=[]; al_=np.linspace(.14,.90,15)*np.pi
    for a_ in al_:
        R_=.044+.010*np.cos(a_-2.2); rows.append([(lambda y,z_:(np.array([near(sq,y,z_,.0045)-.0006,y,z_]),inn))(cz_[1]+np.sin(a_)*(.008+(R_-.008)*v_),cz_[2]+np.cos(a_)*(.008+(R_-.008)*v_)) for v_ in np.linspace(0,1,10)])
    G=np.array([[q_[0] for q_ in r_] for r_ in rows])
    for _ in range(4): H_=G.copy(); H_[1:-1,:,0]+=.25*(G[:-2]+G[2:]-2*G[1:-1])[:,:,0]; H_[:,1:-1,0]+=.25*(G[:,:-2]+G[:,2:]-2*G[:,1:-1])[:,:,0]; G=np.maximum(G*[1,0,0],H_*[1,0,0])*[1,0,0]*.5+H_*[.5,0,0]+G*[0,1,1]
    V,F=sheet([[(q_+[.0024,0,0],inn) for q_ in r_] for r_ in G],.0035); add('muscle','側頭筋（作図）',V,F,np.tile(hd,(len(V),1)),9999,True)
    # ---- 皮膚からはみ出す分を測り、内側へ寄せる ----
    # 比べる皮膚は、その部品とつながる体節のものだけにする（気をつけの姿勢では手が太ももに触れているため）
    # ---- 皮膚からはみ出た分を内へ寄せる。腕と胴が重ならない「腕を開いた姿勢」で、皮膚の面までの距離を測る ----
    comp0=max(trimesh.graph.connected_components(np.r_[f[:,[0,1]],f[:,[1,2]]],nodes=np.arange(len(z))),key=len); ok=np.zeros(len(z),bool); ok[comp0]=True
    skin_f=f[ok[f].all(1)&~info['cavity']]; dist_=Surface(h1,skin_f); dist0=Surface(v,skin_f); rep={}   # 足の指は靴でならす前の皮膚で測り、骨の形は変えない
    def topose(w):   # 気をつけ→開いた姿勢（頂点ごとの行列）
        A_=np.einsum('nj,jab->nab',w,np.stack([R[n] for n in NAMES])); b_=w@np.stack([P[n]-R[n]@Pz2[n] for n in NAMES]); return A_,b_
    for i,(kind,name,V,F,w,col) in enumerate(sk_parts):
        A_,b_=topose(w); X=np.einsum('nab,nb->na',A_,V)+b_; X0=X.copy(); toe_='phalanx' in name and 'toe' in name; dist=dist0 if toe_ or 'metatarsal' in name or name=='長趾伸筋' else dist_; s0,_=dist(X); cap_=(.008 if w[:,[IDX[x+s_] for x in('an','to') for s_ in 'LR']].sum()>.5*len(w) else .004) if kind=='bone' else .012; gap=.0025 if kind=='bone' else .0012
        LP=lap(F,len(V))
        for _ in range(5):
            s1,n1=dist(X); m=s1>-gap
            if toe_ or not m.any(): break
            dv=X-n1*(np.clip(s1+gap,0,.02)*m)[:,None]-X0
            dv=np.where(m[:,None],dv,dv*.5+(LP@dv)*.5); ln_=np.linalg.norm(dv,axis=1,keepdims=True); X=X0+dv*np.minimum(1,cap_/np.maximum(ln_,1e-9))
        s2,_=dist(X); rep.setdefault(kind,[]).append((name,float((s0>.001).mean()),float(s0.max()*1000),float((s2>.001).mean()),float(s2.max()*1000),float(np.linalg.norm(X-X0,axis=1).mean()*1000)))
        sk_parts[i]=(kind,name,np.linalg.solve(A_,(X-b_)[:,:,None])[:,:,0],F,w,col)
    for k,L in rep.items(): print(k,'はみ出し 前 %.1f%% → 後 %.1f%%（動かした量 平均%.1fmm）'%(100*np.mean([a[1] for a in L]),100*np.mean([a[3] for a in L]),np.mean([a[5] for a in L])),'残り',[(a[0],round(a[3]*100),round(a[4],1)) for a in sorted(L,key=lambda a:-a[4])[:14:2]])
    # 目玉・口の中など、表から見えない部品を落とす
    comp=trimesh.graph.connected_components(f[:,[0,1]].tolist()+f[:,[1,2]].tolist(),nodes=np.arange(len(z))); comp=sorted(comp,key=len,reverse=True); print('皮膚の部品',[len(c) for c in comp][:6])
    data=dict(v=v,z=z,zz=zz,vb=vbd,P=P,R=R,f=f,W=W,cloth=cloth_f,eye=eye_c,chin=CH[0][3],off=off,Pz=Pz2,dz=dz,parts=sk_parts,info=info,rep=rep,zshell=zshell,comp=[np.array(c) for c in comp]); 
    if len(sys.argv)>2: import pickle; pickle.dump(data,open(sys.argv[2],'wb'))
    return data

# へのへのもへじ の筆の線。見る人から見て x は右、y は上。面の幅・高さの半分を1とする
def _he(x,y,w,h): return [(x-w*.5,y-h*.45),(x-w*.30,y+h*.15),(x-w*.14,y+h*.5),(x+w*.06,y+h*.25),(x+w*.5,y-h*.5)]
def _no(x,y,r,q): return [(x+a*r,y+b*r*q) for a,b in((.12,.62),(.0,.05),(-.22,-.50),(-.55,-.62),(-.88,-.20),(-.78,.42),(-.30,.84),(.28,.82),(.78,.42),(.86,-.14),(.58,-.62),(.12,-.92))]
INK=[(_he(-.40,.56,.62,.20),.050),(_he(.40,.56,.62,.20),.050),(_no(-.39,.19,.23,.74),.042),(_no(.39,.19,.23,.74),.042),
 ([(.02,.20),(-.02,.02),(-.05,-.16),(.0,-.30),(.12,-.34),(.21,-.26),(.20,-.15)],.042),([(-.14,.06),(.0,.065),(.13,.08)],.036),([(-.16,-.07),(-.02,-.065),(.12,-.05)],.036),
 (_he(0,-.54,.72,.16),.050),
 ([(-.80,.30),(-.83,.05),(-.80,-.25),(-.67,-.55),(-.42,-.77),(-.08,-.86),(.27,-.80),(.55,-.62),(.72,-.38)],.052),([(.72,.02),(.78,-.08)],.044),([(.84,.07),(.89,-.03)],.044)]
def mask(d,na,nr,step,pad=.002):
    """屋台のお面：なめらかにふくらんだ1枚の板が、鼻や頬の形をなぞらずに顔の前を覆う。ふちは短く後ろへ折る。後ろは開いている。図柄は「へのへのもへじ」。
    返り値は頂点・面・法線・色（0地 2ふち 3墨）"""
    from scipy.interpolate import CubicSpline
    ex=d['eye']; zz=d['zz']; c0=d['comp'][0]; q=zz[c0][d['W'][c0][:,IDX['head']]>.5]; q=q[q[:,2]>ex[2]-.085]
    y0,y1=d['chin']-.001,ex[1]+.047; yc,h,a=(y0+y1)/2,(y1-y0)/2,.0715; egg=lambda Y:1-.10*np.clip(-Y,0,1)**2     # 下が少し細い卵形
    dome=lambda X,Y:-.076*(1-np.sqrt(np.clip(1-(.955*X)**2,.02,1)))-np.where(Y>0,.012,.024)*np.abs(Y)**2.3     # 左右は顔の丸みに沿って回り込み、上下はゆるく丸い
    X,Y=q[:,0]/a,(q[:,1]-yc)/h; X=X/egg(Y); ins=np.abs(X)**2.3+np.abs(Y)**2.3<np.where(Y>.5,1.12,.93); top=(q[ins][:,2]-dome(X[ins],Y[ins])).max()+pad
    P_=lambda X,Y,dz=0:np.stack([X*egg(Y)*a,Y*h+yc,dome(X,Y)+top+dz],1)
    an=np.arange(na)/na*2*np.pi; e=2/2.3; ca,sa=np.sign(np.cos(an))*np.abs(np.cos(an))**e,np.sign(np.sin(an))*np.abs(np.sin(an))**e
    V=np.concatenate([P_(np.zeros(1),np.zeros(1))]+[P_(ca*i/nr,sa*i/nr) for i in range(1,nr+1)]); F=[[0,1+j,1+(j+1)%na] for j in range(na)]
    for i in range(nr-1): o,p=1+i*na,1+(i+1)*na; F+=[x for j in range(na) for x in([o+j,p+(j+1)%na,o+(j+1)%na],[o+j,p+j,p+(j+1)%na])]
    F=np.array(F); n=normals(V,F); c=np.zeros(len(V),int)
    # ふち：丸く折り、後ろへ短く折る。後ろは開いた板なので、裏の面も作る
    E=P_(ca,sa); back=E[:,2]-.011
    out=np.stack([ca/a,sa/h,0*ca],1); out/=np.linalg.norm(out,axis=1,keepdims=True); ring=[E,E+out*.0022+[0,0,-.0005],E+out*.0030+[0,0,-.0030],np.c_[(E+out*.0016)[:,:2],back]]
    RV=np.concatenate(ring); rim=np.array([x for k_ in range(3) for j in range(na) for x in([k_*na+j,(k_+1)*na+(j+1)%na,k_*na+(j+1)%na],[k_*na+j,(k_+1)*na+j,(k_+1)*na+(j+1)%na])]); rn=normals(RV,rim)
    inn=np.r_[V[:-na]-[0,0,.0016],np.c_[(E+out*.0012)[:,:2],back]]; Vs_,Fs_,ns_,cs_=[V,RV,inn],[F,rim+len(V),F[:,::-1]+len(V)+len(RV)],[n,rn,-n],[c,np.full(len(RV),2),np.full(len(V),2)]; b0=2*len(V)+len(RV)
    # 墨：面から少し浮かせた帯。入りは丸く、終わりは細く払う
    for pts,wd in INK:
        pt=np.array(pts)*[a,h]; u=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pt,axis=0),axis=1))]; m_=max(2,int(round(u[-1]/step))); sp=CubicSpline(u,pt,bc_type='natural') if len(pts)>2 else None; uu=np.linspace(0,u[-1],m_+1)
        C=sp(uu) if sp else pt[0]+(pt[1]-pt[0])*(uu/u[-1])[:,None]; T=sp(uu,1) if sp else np.repeat([pt[1]-pt[0]],m_+1,0); T/=np.linalg.norm(T,axis=1,keepdims=True); N=np.c_[-T[:,1],T[:,0]]; x=uu/u[-1]; w=wd*a*(1.05-.55*np.clip((x-.72)/.28,0,1)**1.5); w[0]*=.75
        C=np.r_[C[:1]-T[:1]*wd*a*.35,C]; N=np.r_[N[:1],N]; w=np.r_[w[0]*.45,w]
        L=np.concatenate([C+N*w[:,None],C-N*w[:,None]])/[a,h]; Yq=L[:,1]; B_=P_(L[:,0]/egg(Yq),Yq); k_=len(C); f_=np.array([x_ for i in range(k_-1) for x_ in([i,k_+i,k_+i+1],[i,k_+i+1,i+1])]); nb=normals(B_,f_)
        Vs_.append(B_+nb*.0011); Fs_.append(f_+b0); ns_.append(nb); cs_.append(np.full(len(B_),3)); b0+=len(B_)
    V,F,n,c=np.concatenate(Vs_),np.concatenate(Fs_),np.concatenate(ns_),np.concatenate(cs_); fl=(np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]])*n[F].mean(1)).sum(1)<0; assert not fl.any()
    w=np.zeros((len(V),len(NAMES))); w[:,IDX['head']]=1; fr_=ins&(q[:,2]>ex[2]-.03); g_=top+dome(X[fr_],Y[fr_])-q[fr_][:,2]
    print('お面 三角形',len(F),'幅%.0f 高さ%.0fmm'%(a*2000,h*2000),'顔とのすき間 %.1f〜%.1fmm'%(g_.min()*1000,np.percentile(g_,95)*1000),'法線z',n[0].round(2)); return V,F,n,c,w
nrm3=lambda a:a/np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1e-9)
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
    z,zz,f,W=d['z'],d['zz'],d['f'],d['W']; off,Pz=d['off'],d['Pz']
    k=1.6/np.ptp(z[:,1]); y0=zz[:,1].min(); hip=Pz['pelvis']; tf=lambda V:(V-[0,y0,0])*k
    joints={n:[round(float(x*k),5) for x in off[n]] for n in NAMES}; joints['pelvis']=[0,round(float((hip[1]-y0)*k),5),0]
    shift=np.array([0,0,hip[2]*k])
    tf2=lambda V:tf(V)-shift
    names=dict(TREE); idx=lambda *a:[IDX[x] for x in a]
    # 皮膚：いちばん大きい部品だけを使う（目は仮面の下なので描かない）
    main_c=d['comp'][0]; keep=np.zeros(len(z),bool); keep[main_c]=True; cav=d['info']['cavity']; f=f.copy(); f0=f; f=f[~cav]
    def sub(V,mask,F,*rest): ix=np.where(mask)[0]; m=-np.ones(len(V),int); m[ix]=np.arange(len(ix)); F2=F[mask[F].all(1)]; return V[ix],m[F2],*[r[ix] for r in rest]
    V,F,w,zb,vb,zsh=sub(zz,keep,f,W,z,d['vb'],d['zshell'])
    from scipy.spatial import cKDTree as KT
    # 面ごとに色を決め、色の境目で頂点を分ける（境目をはっきりさせる）
    # 法線は色で分ける前の面でならす
    enc=lambda n:np.round(n*127).astype('i1').view('u1')
    nn=normals(V,F); cn=list(d['cloth'])
    e_=np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),1); eu,ec=np.unique(e_,axis=0,return_counts=True); rim=np.zeros(len(V),bool); rim[eu[ec==1].ravel()]=True
    rim&=(V[:,1]<d['eye'][1]-.03)&(w[:,IDX['head']]>.3)
    for _ in range(2): rim[F[rim[F].any(1)].ravel()]=True
    nn[rim]=.35*nn[rim]+np.array([0,-.35,.6])   # 唇の内側の縁は上を向くので光って見える。前向きにして抑える
    ar=[V,w,nn]+[d['cloth'][q][keep] for q in cn]; Fc,ar,nm_=fill(F,ar,lambda lp:V[lp][:,1].mean()<d['eye'][1]-.03)   # 口の中は描かず、暗い色でふさぐ
    ar.append(np.r_[np.zeros(len(V)),np.ones(len(ar[0])-len(V))])
    for q in('hair','neck','waist','sleeve','short','shoe'): Fc,ar,_=cut(Fc,ar[3+cn.index(q)],ar)
    Vc,wc,nc=ar[:3]; m_={q:ar[3+i][Fc].mean(1) for i,q in enumerate(cn)}; fc=np.zeros(len(Fc),int)
    fc[(m_['leg']<0)&(m_['head']<0)&(m_['sleeve']>=0)&(m_['neck']>=0)&(m_['waist']<=0)]=1; fc[(m_['arm']<0)&(m_['short']>=0)&(m_['waist']>0)]=2; fc[(m_['hair']>=0)]=3; fc[(m_['leg']>0)&(m_['shoe']>=0)]=4; fc[ar[-1][Fc].max(1)>0]=3
    nc=nc/np.maximum(np.linalg.norm(nc,axis=1,keepdims=True),1e-9); key=Fc*16+fc[:,None]; u,inv=np.unique(key.ravel(),return_inverse=True)
    ref=dict(skin=pack(tf2(Vc[u//16]),inv.reshape(-1,3),wc[u//16],c=u%16,nr=enc(nc[u//16])))
    ref['shell']=pack(tf2(zsh),F,w)
    mV,mF,mn_,mc,mw=mask(d,96,12,.0022); ref['mask']=pack(tf2(mV),mF,mw,c=mc,nr=enc(mn_))
    for kind in('bone','muscle'):
        V_,F_,w_,g,cc,n,lst=[],[],[],[],[],0,[]
        for kd,name,a,b,ww,cl in d['parts']:
            if kd!=kind: continue
            V_.append(a);F_.append(b+n);w_.append(ww);cc.append(cl+(0 if kind=='bone' else 5*(len(lst)//2%3)));g.append(np.full(len(a),len(lst)%256));n+=len(a);lst.append([name,len(a)])
        ref[kind]=pack(tf2(np.concatenate(V_)),np.concatenate(F_),np.concatenate(w_),c=np.concatenate(cc)); ref[kind]['parts']=lst
    # ---- 実用版：形だけを残して面を減らす。色は今のドール型の約束（右＝濃い・左＝明るい・腕の裏・手のひら＝肌色） ----
    # 腕を開いた姿勢で減らす（気をつけの姿勢だと、手と太ももの面がくっつく）
    import pyfqmr
    V0r,w0r=V,w; F,(vb,w),_=fill(F,[vb,w])     # 目と口の穴をふさぐ
    LV=lap(F,len(vb)); g0=lambda *b_:w[:,idx(*b_)].sum(1); so_=np.clip(np.stack([g0('head')*1.2,g0('anL','anR','toL','toR')]),0,1); sm=vb.copy()
    for i in range(220):     # 顔・耳・足の指の細部は捨てる（頭の大きさは変えない）
        for l_ in(.6,-.63 if i>6 else -.5): sm=sm+(LV@sm-sm)*l_*so_.sum(0).clip(0,1)[:,None]
    soft=np.zeros(len(vb))
    vb0=vb; vb=sm+normals(sm,F)*(.0015*soft)[:,None]
    half=(vb0[F][:,:,0]>-1e-5).all(1); hv=np.unique(F[half]); mp2=-np.ones(len(vb),int); mp2[hv]=np.arange(len(hv)); ms=pyfqmr.Simplify(); ms.setMesh(vb[hv],mp2[F[half]]); ms.simplify_mesh(target_count=1500,aggressiveness=4,preserve_border=False,verbose=False)
    Qh,Fh,_=ms.getMesh(); Qh=np.asarray(Qh,float); Fh=np.asarray(Fh,int); e_=np.sort(np.concatenate([Fh[:,[0,1]],Fh[:,[1,2]],Fh[:,[2,0]]]),1); ue,ct=np.unique(e_,axis=0,return_counts=True); bd=np.unique(ue[ct==1]); bd=bd[np.abs(Qh[bd,0])<.02]; Qh[bd,0]=0
    nb=np.setdiff1d(np.arange(len(Qh)),bd); mir=np.arange(len(Qh)); mir[nb]=len(Qh)+np.arange(len(nb)); Q=np.r_[Qh,Qh[nb]*[-1,1,1]]; Fs=np.r_[Fh,mir[Fh][:,::-1]]
    dd,ii=KT(vb).query(Q,k=3); iw=1/(dd+1e-5); ws=(w[ii]*iw[:,:,None]).sum(1); ws/=ws.sum(1,keepdims=True)
    g=lambda *b_:ws[:,idx(*b_)].sum(1); ALLF=lambda s_:[f'f{i}{c_}{s_}' for i in range(5) for c_ in 'ab']; Vs=zero_pose(Q,ws,d['P'],d['R'],d['Pz']); Q0,Fs0=Q,Fs
    fd={}; eye=d['eye']
    for s_,sg in(('R',-1),('L',1)):
        fd['arm'+s_]=g(*[x+s_ for x in('sh','shT','el','fr','frT','wr')],*ALLF(s_))-.5; fd['hand'+s_]=Pz['wr'+s_][1]+.004-Vs[:,1]
        fd['leg'+s_]=np.minimum((Pz['hp'+s_][1]-.012+.62*(Vs[:,0]*sg-Pz['hpL'][0])-Vs[:,1])*12,np.minimum((g(*[x+s_ for x in('hp','hpT','kn','an','to')])-.03)*12,Vs[:,0]*sg*12+1e-6)); fd['back'+s_]=Vs[:,2]-Pz['sh'+s_][2]
    fd['head']=g('head')-.5; ax=np.abs(Vs[:,0]); ex=eye[1]
    bx,by=.052,Pz['shL'][1]; fd['bx1']=ax-(bx-.0045); fd['bx2']=(bx+.0045)-ax; fd['bx3']=(bx+.036)-ax; fd['by1']=Vs[:,1]-(by-.088); fd['by2']=Vs[:,1]-(by-.079); fd['by3']=(by-.012)-Vs[:,1]   # 肩甲骨の印（内側の縦線＋下の横線）
    fn=list(fd); ar=[Q,ws,Vs,normals(Vs,Fs)]+[fd[q] for q in fn]; A_=lambda q:ar[4+fn.index(q)]; fm=lambda q:A_(q)[Fs].mean(1)
    def go(q,mask=None):
        global_=cut(Fs,A_(q),ar,mask); return global_[0],global_[1]
    for q in('armR','armL','legR','legL','head'): Fs,ar=go(q)
    for s_ in 'RL':
        Fs,ar=go('hand'+s_,fm('arm'+s_)>0); Fs,ar=go('back'+s_,fm('arm'+s_)>0)
    face=lambda:(fm('head')>0)&(ar[3][Fs][:,:,2].mean(1)>.25)&(np.abs(ar[2][Fs][:,:,1].mean(1)-ex)<.075)&(np.abs(ar[2][Fs][:,:,0]).min(1)<.045)
    rear=lambda:(fm('head')<0)&(fm('armR')<0)&(fm('armL')<0)&(ar[3][Fs][:,:,2].mean(1)<-.2)&(np.abs(ar[2][Fs][:,:,1].mean(1)-by+.05)<.06)&(np.abs(ar[2][Fs][:,:,0]).mean(1)<.11)
    for q in('bx1','bx2','bx3','by1','by2','by3'): Fs,ar=go(q,rear())
    Q,ws,Vs,ns=ar[:4]; ns=ns/np.maximum(np.linalg.norm(ns,axis=1,keepdims=True),1e-9); P_=lambda *q:np.logical_and.reduce([fm(x)>0 for x in q])
    role=np.zeros(len(Fs),int)  # 0胴 1頭 2右 3左 4右腕の裏 5左腕の裏 6手のひら 7手の甲 8顔のT 9肩甲骨の印
    F_,R_=face(),rear(); role[P_('head')]=1; role[R_&((P_('bx1','bx2','by1','by3'))|(P_('bx1','bx3','by1')&~P_('by2')))]=9
    for s_,a,b in(('R',2,4),('L',3,5)):
        am,hm,bk,lg=P_('arm'+s_),P_('hand'+s_)&P_('arm'+s_),~P_('back'+s_),P_('leg'+s_); role[am]=np.where(bk[am],b,a); role[hm]=np.where(bk[hm],7,6); role[lg&~am]=a
    key=Fs*16+role[:,None]; u,inv=np.unique(key.ravel(),return_inverse=True)
    mV,mF,mn_,mc,mw=mask(d,28,5,.0055,.0065); k_=len(u); use=dict(body=pack(tf2(np.r_[Vs[u//16],mV]),np.r_[inv.reshape(-1,3),mF+k_],np.r_[ws[u//16],mw],c=np.r_[u%16,np.array([10,8,11,12])[mc]],nr=enc(np.r_[ns[u//16],mn_])))   # 顔は仮面
    # 形の差（実寸 mm）：基準の皮膚と実用版の面のあいだの距離
    a,b_=Surface(vb0,F),Surface(Q0,Fs0,6); uq=np.unique(F); d1=np.zeros(len(vb0)); d1[uq]=np.abs(b_(vb0[uq])[0])*1000; d2=np.abs(a(Q0)[0])*1000; dist=np.r_[d1[uq],d2]
    by=w.argmax(1); print('実用版の差 体節別 平均/95%', {NAMES[j]:(float(round(d1[by==j].mean(),1)),float(round(np.percentile(d1[by==j],95),1))) for j in np.unique(by) if (by==j).sum()>20 and NAMES[j][-1]!='R'}); im=d1.argmax(); print('最大',d1.max().round(1),NAMES[by[im]],vb0[im].round(3))
    hc=V0r[w0r[:,IDX['head']]>.5]; rng=np.random.default_rng(0)
    meta=dict(names=NAMES,parent=[IDX[p] if p else -1 for _,p in TREE],joints=joints,realHeight=HEIGHT_M,scale=float(k),
      headC=[round(float(x),4) for x in ((tf2(hc).max(0)+tf2(hc).min(0))/2-tf2(Pz['head'][None])[0])],headR=[round(float(x),4) for x in np.ptp(tf2(hc),axis=0)/2],
      rollR={j_:round(float((Pz[j_][2]-V0r[(np.abs(V0r[:,1]-Pz[j_][1]-(.0 if j_!='pelvis' else -.02))<.03)&(np.abs(V0r[:,0])<.05)][:,2].min())*k),4) for j_ in('neck','chest','spine2','spine','pelvis')},   # 背中で転がる時の、関節から背中の面までの厚み
      tips={f'f{i}':round(float((Pz[f'f{i}bL'][1]-V0r[w0r[:,IDX[f'f{i}bL']]>.5][:,1].min())*k),4) for i in range(5)},   # 指の先の関節から指先までの長さ
      handTip=[round(float(x*k),4) for x in (Pz['f2bL']-Pz['wrL'])], footFront=float((z[W[:,IDX['toL']]>.3][:,2].max()-Pz['anL'][2])*k))
    # 体節の重さ・重心・慣性（子どもの人形の物理。単位：質量は割合、長さは人形の座標）
    import inertia; sg_,iv=inertia.segments(d['v'],f0[keep[f0].all(1)],d['W'],NAMES,d['P'],d['R'],MASS_KG); meta['mass']=MASS_KG
    fr_=inertia.fractions(sg_,AGE); meta['body']={n_:[round(fr_[n_],5),[round(float(x)*k,4) for x in c_],[round(float(I_[a_][b_]/m_)*k*k,6) for a_,b_ in((0,0),(1,1),(2,2),(0,1),(0,2),(1,2))]] for n_,(m_,c_,I_) in sg_.items()}
    rep=dict(real={k_:round(x,3) for k_,x in d['info'].items() if k_!='cavity'},shape_mm=dict(mean=round(float(dist.mean()),2),p95=round(float(np.percentile(dist,95)),2),max=round(float(dist.max()),2)),
      triangles=dict(reference_skin=len(F),reference_bone=ref['bone']['t'],reference_muscle=ref['muscle']['t'],practical=use['body']['t']),
      outside_pct={k_:round(float(np.mean([a_[3] for a_ in L])*100),2) for k_,L in d['rep'].items()})
    rep['mass_pct_model_vs_jensen']=inertia.compare(sg_,MASS_KG,AGE); rep['mass_fill']={k_:round(x,3) for k_,x in iv.items()}
    head='// 生成物：tools/child/build.py で作る。直接直さない。出典と利用条件は docs/child-model.md（Anny: Apache 2.0 / BodyParts3D: CC BY 4.0, DBCLS）\n'
    js=lambda n,o:(OUT/n).write_text(head+o+'\n',encoding='utf-8'); J=lambda o:json.dumps(o,ensure_ascii=False,separators=(',',':'))
    js('practical.js','window.CHILD9='+J(dict(meta=meta,use=use))+';'); js('reference.js','window.CHILD9_REF='+J(ref)+';')
    (OUT/'report.json').write_text(json.dumps(rep,ensure_ascii=False,indent=1),encoding='utf-8'); print(json.dumps(rep,ensure_ascii=False)); print(meta['joints'],meta['headC'],meta['headR'])
if __name__=='__main__': emit(main(sys.argv[1]))
