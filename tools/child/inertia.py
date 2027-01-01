"""体節ごとの重さ・重心・回りにくさ（慣性）を、体の形から計算する。

皮膚の内側を 5mm の粒で埋め、粒を一番近い皮膚の結びつき（どの骨について動くか）で体節に分け、体節の密度を掛ける。
密度：Dempster 1955（Winter の教科書の表）。重さの割合は Jensen 1986 の子どもの式（4〜15歳の男児12人の写真計測）を使い、重心の位置と慣性の形は人形から取る。
形から出した割合との差は report.json に残す（形の境目の取り方が違うので一致はしない）。
"""
import numpy as np
from scipy.spatial import cKDTree
SEG=['pelvis','spine','spine2','chest','neck','head']+[a+s for s in 'RL' for a in('sh','el','wr','hp','kn','an')]
DENS=dict(pelvis=1.01,spine=1.01,spine2=.97,chest=.92,neck=1.11,head=1.11,sh=1.07,el=1.13,wr=1.16,hp=1.05,kn=1.09,an=1.10)
JENSEN=dict(torso=(-.0006,.4246),hp=(.00364,.06634),kn=(.00122,.03809),an=(.00015,.0187),head=(-.0114,.2376),sh=(.00084,.022),el=(.00018,.01469),wr=(-.00003,.00898))
def owner(n):
    """関節の名前 → その動きに付いていく体節"""
    if n in SEG: return n
    s=n[-1]; b=n[:-1]
    if b in('cl','sc'): return 'chest'
    return {'fr':'el','frT':'el','shT':'sh','hpT':'hp','to':'an'}.get(b,'wr')+s
def fill(V,F,h):
    """閉じた面の内側の格子点（z方向の線と面の交わりを数える）"""
    lo=V.min(0)-h; n=np.ceil((V.max(0)-lo)/h).astype(int)+2; gx=lo[0]+(np.arange(n[0])+.5137)*h; gy=lo[1]+(np.arange(n[1])+.4871)*h; hit=[]
    T=V[F]
    for a,b,c in T:
        i0,i1=np.searchsorted(gx,[min(a[0],b[0],c[0]),max(a[0],b[0],c[0])]); j0,j1=np.searchsorted(gy,[min(a[1],b[1],c[1]),max(a[1],b[1],c[1])])
        if i0==i1 or j0==j1: continue
        X,Y=np.meshgrid(gx[i0:i1],gy[j0:j1],indexing='ij'); d=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        if abs(d)<1e-14: continue
        u=((X-a[0])*(c[1]-a[1])-(Y-a[1])*(c[0]-a[0]))/d; v=((b[0]-a[0])*(Y-a[1])-(b[1]-a[1])*(X-a[0]))/d; I,J=np.nonzero((u>=0)&(v>=0)&(u+v<=1))
        for i,j in zip(I,J): hit.append((i+i0,j+j0,a[2]+u[i,j]*(b[2]-a[2])+v[i,j]*(c[2]-a[2]),1 if d>0 else -1))
    hit=np.array(hit); o=np.lexsort((hit[:,2],hit[:,1],hit[:,0])); hit=hit[o]; gz=lo[2]+(np.arange(n[2])+.5)*h; P=[]
    key=hit[:,0]*n[1]+hit[:,1]; cut=np.r_[0,np.nonzero(np.diff(key))[0]+1,len(key)]
    for a,b in zip(cut,cut[1:]):
        w=np.zeros(len(gz)); 
        for q in hit[a:b]: w+=np.where(gz>q[2],-q[3],0)   # 下から入って(-)上へ出る(+)
        k=np.nonzero(w>0)[0]; P.append(np.c_[np.full(len(k),gx[int(hit[a,0])]),np.full(len(k),gy[int(hit[a,1])]),gz[k]])
    return np.concatenate(P)
def segments(V,F,W,names,P,R,mass,h=.005):
    """V,F,W は腕と脚を開いた姿勢の皮膚（実寸 m。気をつけの姿勢では腕が胴に重なる）、P,R は関節の位置と向き。返り値：{体節:(質量kg, 関節から見た重心, 重心まわりの慣性3x3)}"""
    X=fill(V,F,h); used=np.unique(F); d,i=cKDTree(V[used]).query(X,k=8); w=1/np.maximum(d,1e-4)**2; own=np.array([SEG.index(owner(n)) for n in names])
    Ws=np.zeros((len(V),len(SEG))); np.add.at(Ws.T,own,W.T); lab=np.einsum('nk,nks->ns',w,Ws[used][i]).argmax(1)
    rho=np.array([DENS.get(s) or DENS[s[:-1]] for s in SEG]); k=mass/(rho[lab].sum()*h**3*1000); out={}
    for j,s in enumerate(SEG):
        x=(X[lab==j]-P[s])@R[s]; m=len(x)*h**3*1000*rho[j]*k; c=x.mean(0); q=x-c; S=q.T@q/len(x); I=(np.trace(S)*np.eye(3)-S+np.eye(3)*h*h/6)*m; out[s]=(m,c,I)
    return out,dict(volume=len(X)*h**3*1000,density_scale=float(k))
def compare(seg,mass,age):
    g=lambda n:seg[n][0]/mass*100; tot=dict(torso=sum(g(x) for x in('pelvis','spine','spine2','chest')),head=g('neck')+g('head'),**{k:(g(k+'R')+g(k+'L'))/2 for k in('sh','el','wr','hp','kn','an')})
    return {k:(round(v,2),round((JENSEN[k][0]*age+JENSEN[k][1])*100,2)) for k,v in tot.items()}
def fractions(seg,age):
    """重さの割合：手足・頭・胴は Jensen の式、胴と頭首の中の分け方は形の比"""
    J={k:a*age+b for k,(a,b) in JENSEN.items()}; g={'torso':('pelvis','spine','spine2','chest'),'head':('neck','head')}; g.update({k:(k+'R',k+'L') for k in('sh','el','wr','hp','kn','an')}); o={}
    for k,ns in g.items():
        t=sum(seg[n][0] for n in ns)
        for n in ns: o[n]=J[k]*(.5*2 if k not in('torso','head') else seg[n][0]/t)
    T=sum(o.values()); return {n:v/T for n,v in o.items()}
