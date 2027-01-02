"""子どもの人形の力学：骨組み・体節の重さ・皮膚の接点から、動きが物理として成り立つかを調べる。

単位は実物（m, kg, s）。人形の座標は実物の scale 倍なので、読み込む時に割る。
analyse(Rw,p,fps) が検査の入口：重心の加速と回転の勢いの変化から、床が出すべき力を求め、床に触れている皮膚が
「押す向きだけ・摩擦の範囲」で出せるかを調べる。出せなかった分（unsup）が大きいほど、見えない手に支えられた動き。
"""
import json,base64,pathlib,numpy as np,torch
from scipy.optimize import nnls
OUT=pathlib.Path(__file__).resolve().parents[2]/'models/child9'; G=9.8; MU=.7   # MU: 足の裏・手のひらと体操マットの摩擦（仮定）
def load(name,var):
    s=(OUT/name).read_text(encoding='utf-8'); return json.loads(s[s.index(var)+len(var)+1:].rstrip().rstrip(';'))
def support(X,sc):
    """点ごとの、足場の上面の高さ。sc＝{'board':(手前z,奥z,手前の高さ,奥の高さ,幅の半分), 'box':(手前z,奥z,幅の半分,高さ)}（m、進む向き +Z）。無ければ床（0）"""
    o=X[...,1]*0
    if not sc: return o
    if 'board' in sc: a,b,h0,h1,w=sc['board']; u=(X[...,2]-a)/(b-a); d=sc.get('bend'); d=0 if d is None else torch.as_tensor(d,dtype=X.dtype)[:,None]; o=torch.where((u>=0)&(u<=1)&(X[...,0].abs()<w),h0+(h1-h0-d)*u.clamp(0,1),o)
    if 'box' in sc: a,b,w,H=sc['box']; o=torch.where((X[...,2]>a)&(X[...,2]<b)&(X[...,0].abs()<w)&(X[...,1]>H-.10),torch.full_like(o,H),o)
    return o
def bend(X,fn,sc):
    """ロイター板のたわみ（高い側の端の下がり、m）。床に付く低い側の端を軸に上の板が回り、板ばねが押し返す。fn＝点ごとの押す力（N）。
    sc['spring']＝足をつく所（端から約1/3、u=.66）で測った時のばねの強さ N/m"""
    a,b,h0,h1,w=sc['board']; u=(X[...,2]-a)/(b-a); on=((u>=0)&(u<=1)&(X[...,0].abs()<w)&(X[...,1]<h1+.10)).to(X.dtype); return ((fn*on*u.clamp(0,1)).sum(1)/(sc['spring']*.66**2)).clamp(max=h1-.02)
def inbox(X,sc):
    """跳び箱の横の面から、どれだけ中へ入ったか（上面のすぐ下10cmは support が受け持つ）"""
    if not sc or 'box' not in sc: return X[...,1]*0
    a,b,w,H=sc['box']; return torch.minimum(torch.minimum(X[...,2]-a,b-X[...,2]),w-X[...,0].abs()).clamp(min=0)*(X[...,1]<=H-.10)
class Body:
    def __init__(s,npts=170,seed=0):
        d=load('practical.js','window.CHILD9'); m=s.meta=d['meta']; k=s.k=m['scale']; s.names=m['names']; s.ix={n:i for i,n in enumerate(s.names)}; s.parent=m['parent']; s.M=m['mass']
        s.off=torch.tensor([m['joints'][n] for n in s.names])/k; s.seg=list(m['body']); s.si=[s.ix[n] for n in s.seg]
        s.m=torch.tensor([m['body'][n][0] for n in s.seg])*s.M; s.c=torch.tensor([m['body'][n][1] for n in s.seg])/k
        I=[]; 
        for n in s.seg: a=m['body'][n][2]; I.append([[a[0],a[3],a[4]],[a[3],a[1],a[5]],[a[4],a[5],a[2]]])
        s.I=torch.tensor(I)/k**2*s.m[:,None,None]
        u=d['use']['body']; V=np.frombuffer(base64.b64decode(u['p']),np.int16).reshape(-1,3)/32767*2.5/k; w=np.frombuffer(base64.b64decode(u['w']),np.uint8).reshape(-1,4)/255.; j=np.frombuffer(base64.b64decode(u['j']),np.uint8).reshape(-1,4)
        s.restp=np.zeros((len(s.names),3)); 
        for i,p in enumerate(s.parent): s.restp[i]=s.off[i].numpy()+(s.restp[p] if p>=0 else 0)
        # 補助の骨（ひねりを分ける骨・肩甲骨）は元の骨に読み替える
        alias={n:s.ix[{'shT':'sh','hpT':'hp','frT':'fr','sc':'cl'}.get(n[:-1],n[:-1])+n[-1]] if n[:-1] in('shT','hpT','frT','sc') else i for i,n in enumerate(s.names)}
        j=np.array([alias[n] for n in s.names])[j]; _,q=np.unique(np.round(V,4),axis=0,return_index=True); V,w,j=V[q],w[q],j[q]; w=w/w.sum(1,keepdims=True)
        s.V,s.W,s.J=V,w,j; dom=j[np.arange(len(j)),w.argmax(1)]; s.dom=dom; nm=np.array(s.names)[dom]
        # 接点：床に触れうる所から、離れた順に選ぶ（足の裏・手のひら・背中・頭の後ろは多め）
        g=np.zeros(len(V)); 
        for i,n in enumerate(nm):
            b=n.rstrip('RL'); z=V[i,2]-s.restp[dom[i],2]
            g[i]=2.2 if b in('an','to') and V[i,1]<.03 else 2. if b=='wr' or b[0]=='f' and b!='fr' else 1.3 if b in('pelvis','spine','spine2','chest','neck','head') and V[i,2]<.0 else .8 if b in('kn','hp','an') else .7
        rng=np.random.default_rng(seed); sel=[int(np.argmin(V[:,1]))]; D=np.linalg.norm(V-V[sel[0]],axis=1)
        while len(sel)<npts: i=int((D*g).argmax()); sel.append(i); D=np.minimum(D,np.linalg.norm(V-V[i],axis=1))
        s.pt=np.array(sel); s.ptn=[nm[i] for i in sel]; s.setpts(s.pt)
    def setpts(s,idx):
        rest=np.setdiff1d(np.arange(len(s.V)),idx)[::6]; s.p2=s._bind(rest); s.pw=torch.tensor(s.W[idx],dtype=torch.float32); s.pj=torch.tensor(s.J[idx]); s.pl=torch.tensor(s.V[idx][:,None,:]-s.restp[s.J[idx]],dtype=torch.float32); s.off=s.off.float()
    def _bind(s,idx): return torch.tensor(s.W[idx],dtype=torch.float32),torch.tensor(s.J[idx]),torch.tensor(s.V[idx][:,None,:]-s.restp[s.J[idx]],dtype=torch.float32)
    def points2(s,Rw,pw):
        """床の突き抜けだけを調べる、残りの皮膚の点"""
        w,j,l=s.p2; return ((torch.einsum('tpkab,pkb->tpka',Rw[:,j],l)+pw[:,j])*w[None,:,:,None]).sum(2)
    def fk(s,R,bp,bR):
        """R:{関節:[T,3,3]}（無い関節は回さない）, bp:[T,3] 体の原点, bR:[T,3,3] → 世界の向きと位置 [T,J,3,3],[T,J,3]"""
        Rw,pw=[],[]
        for i,n in enumerate(s.names):
            q=s.parent[i]; A,b=(bR,bp) if q<0 else (Rw[q],pw[q]); pw.append(b+A@s.off[i]); Rw.append(A@R[n] if n in R else A)
        return torch.stack(Rw,1),torch.stack(pw,1)
    def points(s,Rw,pw,idx=None):
        R,p=Rw[:,s.pj],pw[:,s.pj]; return ((torch.einsum('tpkab,pkb->tpka',R,s.pl)+p)*s.pw[None,:,:,None]).sum(2)
    def dyn(s,Rw,pw,dt):
        """重心・体節の重心・回転の勢い（全身の重心まわり）"""
        Rs=Rw[:,s.si]; r=pw[:,s.si]+torch.einsum('tsab,sb->tsa',Rs,s.c); c=(r*s.m[None,:,None]).sum(1)/s.M
        v=(r[1:]-r[:-1])/dt; dR=Rs[1:]@Rs[:-1].transpose(-1,-2); w=torch.stack([dR[...,2,1]-dR[...,1,2],dR[...,0,2]-dR[...,2,0],dR[...,1,0]-dR[...,0,1]],-1)/2/dt
        Rm=Rs[:-1]; Iw=Rm@s.I@Rm.transpose(-1,-2); rm=(r[1:]+r[:-1])/2-((c[1:]+c[:-1])/2)[:,None]; vc=((c[1:]-c[:-1])/dt)[:,None]
        Ls=torch.cross(rm,(v-vc)*s.m[None,:,None],dim=-1)+torch.einsum('tsab,tsb->tsa',Iw,w); return c,r,v,w,Iw,Ls
def analyse(B,Rw,pw,dt,scene=None,gap=.012,smooth=.03,pts=None,ext=None):
    """→ dict(時刻ごと)：c 重心, F 床が出すべき力（体重比）, unsup 床では出せない力（体重比）, cop, pen 最大の沈み(m), slip"""
    from scipy.ndimage import gaussian_filter1d as gf
    with torch.no_grad(): c,r,v,w,Iw,Ls=B.dyn(Rw,pw,dt); X=B.points(Rw,pw).numpy(); c=c.numpy().astype(float); L=Ls.sum(1).numpy().astype(float)
    su=support(torch.tensor(X),scene).numpy(); k=smooth/dt; c_=gf(c,k,axis=0,mode='nearest'); a=np.zeros_like(c); a[1:-1]=(c_[2:]-2*c_[1:-1]+c_[:-2])/dt**2; L_=gf(L,k,axis=0,mode='nearest'); dL=np.zeros_like(c); dL[1:-1]=(L_[1:]-L_[:-1])/dt
    F=B.M*(a+[0,G,0]); T=len(c)
    if ext is not None: e_f,e_p=ext(np.arange(T)*dt); F=F-e_f; dL=dL-np.cross(e_p-c,e_f)   # 手に持った物から受ける力（N）と、その位置
    un=np.zeros(T); cop=np.full((T,3),np.nan); fz=np.zeros((T,X.shape[1]))
    for t in range(T):
        on=np.nonzero(X[t,:,1]-su[t]<gap)[0]
        if not len(on): un[t]=np.linalg.norm(F[t])/(B.M*G); continue
        d=np.array([[MU,1,0],[-MU,1,0],[0,1,MU],[0,1,-MU]]); A=[]
        for i in on:
            q=X[t,i]-c[t]
            for e in d: A.append(np.r_[e,np.cross(q,e)/.25])
        A=np.array(A).T; b=np.r_[F[t],dL[t]/.25]/(B.M*G); f,_=nnls(np.r_[A,np.eye(A.shape[1])*.004],np.r_[b,np.zeros(A.shape[1])]); un[t]=np.linalg.norm(A@f-b); q=f.reshape(-1,4).sum(1); fz[t,on]=q
        if q.sum()>.02: cop[t]=(X[t,on]*q[:,None]).sum(0)/q.sum()
    return dict(c=c,F=F/(B.M*G),unsup=un,cop=cop,pen=np.maximum(0,(su-X[:,:,1]).max(1)),side=inbox(torch.tensor(X),scene).numpy().max(1),X=X,fn=fz,L=L)
def quatR(q): x,y,z,w=q.unbind(-1); return torch.stack([1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w),2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w),2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)],-1).reshape(*q.shape[:-1],3,3)
def clip(B,c,fps):
    dec=lambda t,k:np.frombuffer(base64.b64decode(t),np.int16)/k; n=c['n']; q=torch.tensor(dec(c['q'],32767).reshape(n,-1,4),dtype=torch.float32); q=q/q.norm(dim=-1,keepdim=True); p=torch.tensor(dec(c['p'],c.get('ps',8192)).reshape(n,3),dtype=torch.float32)/B.k
    R=quatR(q); return B.fk({m:R[:,i] for i,m in enumerate(c['names'])},p,R[:,-1])
if __name__=='__main__':
    import tasks; B=Body(600); M=load('motions.js','window.CHILD9_MOTION')
    for id_,c in M['clips'].items():   # ならし方と、動いている両端（速さが決まらない）を見ない決まりは、解く時と同じ
        k=c['child']; T=tasks.TASKS[id_]; Rw,pw=clip(B,k,k['fps']); r=analyse(B,Rw,pw,1/k['fps'],k.get('scene'),smooth=T.get('asm',.03)); e=4 if T.get('cyc') or T.get('free') else 0; u=r['unsup'][e:len(r['unsup'])-e]
        ax=[pw[:,B.ix[j+'L'],0].numpy()-pw[:,B.ix[j+'R'],0].numpy() for j in('an','kn')]
        print(c['name'],'床で出せない力(体重比) 平均%.2f 最大%.2f 0.1超%d%%'%(u.mean(),u.max(),100*(u>.1).mean()),'沈み%.1fcm'%(r['pen'].max()*100),'左右の間の最小 足首%.1fcm ひざ%.1fcm'%(ax[0].min()*100,ax[1].min()*100)); print('  ',' '.join('%.1f:%.2f'%((i+e)/k['fps'],x) for i,x in enumerate(u) if i%3==0))
