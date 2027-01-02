"""力学を満たす動きを解く。技ごとの「だいたいの姿勢の順番」だけを与え、重心・回転の勢い・床の力・関節の力がつり合う動きを探す。

使い方: python solve.py 技 出力.npz [回数]   技の中身は tasks.py
変数：関節の角度（時間の節ごとの滑らかな曲線）、体の位置と傾き、接点ごとの床の力。
床の力は「押す向きだけ・摩擦の範囲・触れている所だけ・すべらない所だけ」で出せる（接触を自分で見つける。Mordatch ら 2012 の考え方）。
"""
import sys,math,warnings,numpy as np,torch
from physics import Body,G,MU,analyse,support,inbox,bend
import os; MU=float(os.environ.get('MU',MU)); TS=float(os.environ.get('TS',1))   # 摩擦と筋力の上限を変えて、解が仮定に左右されるかを調べる時に使う
D=math.pi/180; warnings.filterwarnings('ignore')
# 自由度：名前 → (関節, 軸, 左の向き, 右の向き, 下限, 上限, 力の上限 Nm)。角度は度で、曲げを正とする。力の上限は8歳の脚・腕のおよその値（仮定）
DOF={'spine':('spine','x',1,1,-12,33,70),'spine2':('spine2','x',1,1,-16,25,60),'chest':('chest','x',1,1,-13,12,50),'neck':('neck','x',1,1,-51,48,12),'head':('head','x',1,1,-30,22,8),
 'spineY':('spine','y',1,1,-8,8,50),'spine2Y':('spine2','y',1,1,-12,12,50),'chestY':('chest','y',1,1,-15,15,45),'spineZ':('spine','z',1,1,-10,10,60),'spine2Z':('spine2','z',1,1,-10,10,55),'chestZ':('chest','z',1,1,-10,10,50),'neckY':('neck','y',1,1,-37,37,8),'headY':('head','y',1,1,-44,44,6),'neckZ':('neck','z',1,1,-40,40,10),'headZ':('head','z',1,1,-12,12,8),
 'shF':('sh','x',-1,-1,-60,175,26),'shA':('sh','z',1,-1,-20,175,24),'shR':('sh','y',-1,1,-100,70,12),'el':('el','x',-1,-1,0,151,18),'fr':('fr','y',-1,1,-5,171,4),'wr':('wr','x',-1,-1,-76,78,7),'wrZ':('wr','z',-1,1,-22,37,5),
 'hpF':('hp','x',-1,-1,-23,136,55),'hpA':('hp','z',1,-1,-24,46,40),'hpR':('hp','y',-1,1,-45,45,20),'kn':('kn','x',1,1,0,146,50),'an':('an','x',1,1,-50,58,35),'to':('to','x',-1,-1,-10,70,10)}
SYM=['spine','spine2','chest','neck','head','spineY','spine2Y','chestY','spineZ','spine2Z','chestZ','neckY','headY','neckZ','headZ']
def rot(ax,a):
    c,s=torch.cos(a),torch.sin(a); o,z=torch.ones_like(a),torch.zeros_like(a)
    return torch.stack({'x':[o,z,z,z,c,-s,z,s,c],'y':[c,z,s,z,o,z,-s,z,c],'z':[c,-s,z,s,c,z,z,z,o]}[ax],-1).reshape(*a.shape,3,3)
def basis(T,K):
    """3次Bスプラインの行列（T 時刻 × K 節）。両端の速さは0"""
    x=np.linspace(0,K-1,T); M=np.zeros((T,K))
    for i,u in enumerate(x):
        j=min(int(u),K-2); f=u-j; w=[(1-f)**3/6,(3*f**3-6*f*f+4)/6,(-3*f**3+3*f*f+3*f+1)/6,f**3/6]
        for q,a in zip(range(j-1,j+3),w): q=-q if q<0 else 2*(K-1)-q if q>K-1 else q; M[i,q]+=a
    return torch.tensor(M,dtype=torch.float32)
def even(K,n=1):
    """節を1:2:1でならす行列。節ごとに行き来する細かい揺れを、曲線が表せないようにする（動きがガタつくのを防ぐ）"""
    M=np.zeros((K,K))
    for i in range(K):
        for d,w in((-1,.25),(0,.5),(1,.25)): j=i+d; M[i,-j if j<0 else 2*(K-1)-j if j>K-1 else j]+=w
    return torch.tensor(np.linalg.matrix_power(M,n),dtype=torch.float32)
def even_cyc(K,n=1):
    """周期運動用：両端をつなげて節を1:2:1でならす行列"""
    M=np.zeros((K,K))
    for i in range(K):
        for d,w in((-1,.25),(0,.5),(1,.25)): M[i,(i+d)%K]+=w
    return torch.tensor(np.linalg.matrix_power(M,n),dtype=torch.float32)
def even_free(K,n=1):
    """助走など両端が動く技用：両端2節は残して、内側の節だけを1:2:1でならす行列"""
    M=np.eye(K)
    for i in range(2,K-2): M[i]=0; M[i,i-1]=.25; M[i,i]=.5; M[i,i+1]=.25
    return torch.tensor(np.linalg.matrix_power(M,n),dtype=torch.float32)
def curve(task,T,K,t=None):
    """時刻×節 の行列。普通の技は両端で止まる。free＝両端が動いている技（跳び箱の助走）、cyc＝くり返す技（縄跳び。dur が1回分）"""
    dur=task['dur']; t=np.linspace(0,dur,T) if t is None else t
    if task.get('cyc') or task.get('free'):
        M=np.zeros((len(t),K)); n=K if task.get('cyc') else K-1
        for i,x in enumerate(t):
            x=x/dur*n; j=math.floor(x) if task.get('cyc') else min(int(x),K-2); f=x-j
            for q,a in zip(range(j-1,j+3),[(1-f)**3/6,(3*f**3-6*f*f+4)/6,(-3*f**3+3*f*f+3*f+1)/6,f**3/6]):
                if task.get('cyc'): M[i,q%K]+=a
                elif q<0: M[i,0]+=2*a; M[i,1]-=a
                elif q>K-1: M[i,K-1]+=2*a; M[i,K-2]-=a
                else: M[i,q]+=a
        return torch.tensor(M,dtype=torch.float32)
    return basis(T,K)
class Model:
    def __init__(s,B,cols):
        """cols：自由度の並び。'kn' は左右同じ、'knL'/'knR' は片側"""
        s.B=B; s.cols=cols; s.map=[]
        for i,c in enumerate(cols):
            if c in SYM: j,a,l,_,lo,hi,t=DOF[c]; s.map.append((i,j,a,l)); continue
            b=c[:-1] if c[-1] in 'RL' and c not in DOF else c; j,a,l,r,lo,hi,t=DOF[b]
            if b==c: s.map+=[(i,j+'L',a,l),(i,j+'R',a,r)]
            else: s.map.append((i,j+c[-1],a,l if c[-1]=='L' else r))
        base=[DOF[c if c in DOF else c[:-1]] for c in cols]; s.lo=torch.tensor([b[4]*D for b in base]); s.hi=torch.tensor([b[5]*D for b in base]); s.tm=torch.tensor([float(b[6])*TS for b in base])
    def R(s,q):
        r={}; 
        for i,j,a,sg in s.map: r.setdefault(j,{})[a]=sg*q[:,i]
        o={}
        for j,d in r.items():
            M=None
            for a in 'xzy':
                if a in d: A=rot(a,d[a]); M=A if M is None else M@A
            o[j]=M
        for sd,sx in(('L',1),('R',-1)):   # 鎖骨：腕の上がりに付いていく（lib/mannequin.js の applyRhythm と同じ式）
            d=r.get('sh'+sd,{}); c=torch.ones(q.shape[0])
            for a in 'xz':
                if a in d: c=c*torch.cos(d[a])
            th=torch.acos(c.clamp(-.9999,.9999))/D; o['cl'+sd]=rot('z',sx*((th-30)/150).clamp(0,1)*28*D)
        return o
    def fk(s,q,bp,br):
        """bp 骨盤の位置, br 体の向き（y→x→z の順の角度 [T,3] か、行列）"""
        bR=br if br.dim()==3 else rot('y',br[:,1])@rot('x',br[:,0])@rot('z',br[:,2]); return s.B.fk(s.R(q),bp-bR@s.B.off[0],bR)
CAPS=[('spine2',.072),('chest',.070),('spine',.072)]
def selfhit(B,Rw,pw):
    """体どうしのめり込み：太もも・すね・ひざ と 胴・頭、左右の脚"""
    ix=B.ix; C={n:pw[:,ix[n]]+(Rw[:,ix[n]]@B.c[B.seg.index(n)]) for n in('spine','spine2','chest','head')}; pen=0
    def seg(a,b,x): u=(((x-a)*(b-a)).sum(-1)/((b-a)**2).sum(-1)).clamp(0,1)[:,None]; return (a+u*(b-a)-x).norm(dim=-1)
    for sd in 'LR':
        hp,kn,an,sh,el,wr=[pw[:,ix[n+sd]] for n in('hp','kn','an','sh','el','wr')]; d=(kn-hp); a=hp+d*.35
        for n,r in CAPS: pen=pen+torch.relu(r+.038-seg(a,kn,C[n]))**2+torch.relu(r+.02-seg(el,wr,C[n]))**2
        pen=pen+torch.relu(.088+.035-seg(a,kn,C['head']))**2+torch.relu(.088+.03-seg(kn,an,C['head']))**2+torch.relu(.085+.025-seg(sh+(el-sh)*.5,el,C['head']))**2+torch.relu(.085+.022-seg(el,wr,C['head']))**2
    return pen
def solve(task,iters=3000,log=True,init=None,seed=0):
    torch.manual_seed(seed); torch.set_num_threads(2); B=Body(task.get('pts',150)); m=Model(B,task['cols']); nd=len(m.cols); dur=task['dur']; T=int(round(dur*task.get('fps',40)))+1; dt=dur/(T-1); K=int(round(dur/task.get('knot',.085)))+1; cyc=task.get('cyc'); SC=task.get('scene'); tt=np.linspace(0,dur,T); tk=np.linspace(0,dur,K)
    if cyc: N_=int(round(dur*task['fps'])); dt=dur/N_; K=int(round(dur/task['knot'])); tt=(np.arange(N_+4)-2)*dt; T=len(tt); tk=np.arange(K)/K*dur; fi=torch.tensor((np.arange(T)-2)%N_)
    E_=even_cyc(K,task.get('even',0)) if cyc else even_free(K,task.get('even',0)) if task.get('free') else even(K,task.get('even',1)); bas=curve(task,T,K,tt)@E_; mk=torch.ones(T)
    if cyc or task.get('free'): mk[:2]=0; mk[-2:]=0     # 両端は速さが分からないので、力の式を問わない
    T0=task.get('t0',0.); tq_=tt%dur if cyc else tt-T0; tm=torch.tensor(tt-T0,dtype=torch.float32)   # t0＝助走の分だけ先に始まる時間。技の条件の時刻は、助走を足しても変わらない
    # 手がかりの姿勢（時刻→角度）を滑らかにつないだもの
    def track(keys,t,n):
        o=np.zeros((len(t),n)); ks=np.array([k[0] for k in keys]); V=np.array([k[1] for k in keys],float)
        from scipy.interpolate import PchipInterpolator as P
        return P(ks,V)(t)
    def full(d):
        v=[]; last={c:0. for c in m.cols}
        for t,p in d: last={**last,**p}; v.append((t,[last[c] for c in m.cols]))
        return v
    g=full(task['pose']); nz=float(os.environ.get('JIT',0))
    if nz: rg=np.random.default_rng(seed+7); g=[(t,v if i in(0,1,len(g)-1,len(g)-2) else list(np.array(v)+rg.normal(0,nz,nd))) for i,(t,v) in enumerate(g)]   # 出発点の姿勢をずらす試験（度）
    q0=track(g,tk-T0,nd)*D; b0=np.c_[track(task['pos'],tk-T0,3),track(task['ori'],tk-T0,3)*D]
    q=torch.tensor(q0,dtype=torch.float32); b=torch.tensor(b0,dtype=torch.float32); P=len(B.pt); F=torch.zeros(T,P,3)
    if init is not None: q,b,F=[torch.tensor(init[k]) for k in('q','b','F')]
    guess=torch.tensor(track(g,tq_,nd)*D,dtype=torch.float32); gb=torch.tensor(np.c_[track(task['pos'],tq_,3),track(task['ori'],tq_,3)*D],dtype=torch.float32)
    if init is None:   # 床の力の出発点：床に近い点ほど強く
        with torch.no_grad(): Q,S=bas@q,bas@b; Rw,pw=m.fk(Q,S[:,:3],S[:,3:]); h=B.points(Rw,pw); h=h[:,:,1]-support(h,SC); e=torch.exp(-h.clamp(0)/.02)+.01; F[:,:,1]=(e/e.sum(1,keepdim=True)).sqrt(); F=F[2:-2].clone() if cyc else F
    q.requires_grad_(); b.requires_grad_(); F.requires_grad_(); W=B.M*G
    opt=torch.optim.Adam([dict(params=[q],lr=.012),dict(params=[b],lr=.006),dict(params=[F],lr=.02)]); lr0=[g_['lr']*(1 if init is None else float(os.environ.get('LR','.3'))) for g_ in opt.param_groups]   # 続きから解く時は歩幅を小さく
    ptn=np.array([n.rstrip('RL') if n not in('spine',) else n for n in B.ptn]); hand=torch.tensor([n=='wr' or (n[0]=='f' and n!='fr') for n in ptn]); foot=torch.tensor([n in('an','to') for n in ptn]); headp=torch.tensor([n=='head' for n in ptn]); bh=torch.tensor([n=='head' and B.V[i,2]<B.restp[B.ix['head'],2]-.02 for n,i in zip(ptn,B.pt)]); ctx=dict(task=task,tq=torch.tensor(tq_,dtype=torch.float32),bh=bh,B=B,tm=tm,dt=dt,hand=hand,foot=foot,head=headp,names=B.ptn,D=D,W=W,m=m,cols=m.cols)
    if 'wrlo' in task:   # 体重をかけた手首は、自分で反らす時より深く反る（仮定）
        for i,c in enumerate(m.cols):
            if c.startswith('wr'): m.lo[i]=task['wrlo']*D
    wg=torch.tensor([task.get('gw',{}).get(c if c in DOF else c[:-1],1.) for c in m.cols]); hp=[i for i,c in enumerate(m.cols) if c.startswith('hpF')]; kn=[i for i,c in enumerate(m.cols) if c.startswith('kn')]
    F0=F
    if 'ext' in task: EX=[torch.tensor(v/(W if i==0 else 1),dtype=torch.float32) for i,v in enumerate(task['ext'](tt))]
    for it in range(iters):
        F=F0[fi] if cyc else F0
        u=it/iters if init is None else .5+.5*it/iters; ph=min(1,u/.5); sc=.5*(1+math.cos(math.pi*max(0,(u-.35)/.65)))*.95+.05
        for g_,l in zip(opt.param_groups,lr0): g_['lr']=l*sc
        Q,S=bas@q,bas@b; Rw,pw=m.fk(Q,S[:,:3],S[:,3:]); X=B.points(Rw,pw); c,r,v,w,Iw,Ls=B.dyn(Rw,pw,dt)
        fn=F[:,:,1]**2; fr_=F[:,:,[0,2]]; ft=fr_*(MU*fn/(fr_.norm(dim=-1)+1e-6)).clamp(max=1)[:,:,None]; fw=torch.stack([ft[:,:,0],fn,ft[:,:,1]],-1)   # 体重比
        a=torch.zeros_like(c); a=torch.cat([c[1:2]-c[:1],c[2:]-2*c[1:-1]+c[:-2],c[-2:-1]-c[-1:]])/dt**2; L=Ls.sum(1); dL=torch.cat([L[:1],L[1:]-L[:-1],-L[-1:]])/dt
        Xs=B.points2(Rw,pw); rf=a/G+torch.tensor([0,1.,0])-fw.sum(1); rm=dL/W-torch.cross(X-c[:,None],fw,dim=-1).sum(1)
        if 'ext' in task: rf=rf-EX[0]; rm=rm-torch.cross(EX[1]-c,EX[0],dim=-1)   # 手に持った物から受ける力
        SB=SC; bd=None
        if SC and 'spring' in SC: bd=bend(X,fn*W,SC); SB={**SC,'bend':bd}
        h=X[:,:,1]-support(X,SB); hs=Xs[:,:,1]-support(Xs,SB); vp=torch.cat([X[1:2]-X[:1],(X[2:]-X[:-2])/2,X[-1:]-X[-2:-1]])/dt; l={}
        l['力']=((rf**2).sum(-1)*mk).mean()*task.get('wf',1.)*(4+40*ph); l['回転']=((rm**2).sum(-1)*mk).mean()*task.get('wf',1.)*(60+900*ph)
        l['床']=(torch.relu(-h-.002)**2).sum(1).mean()*3e3+(torch.relu(-hs-.003)**2).sum(1).mean()*2e3+((inbox(X,SC)**2).sum(1).mean()+(inbox(Xs,SC)**2).sum(1).mean()*.5)*2e3; l['離れ']=(fn*torch.relu(h-.003)**2).sum(1).mean()*(600+12000*ph)+(fn*torch.relu(h-.003)).sum(1).mean()*(2+20*ph); l['すべり']=(fn*(vp[:,:,[0,2]]**2).sum(-1)).sum(1).mean()*(.3+6*ph); l['摩擦']=(torch.relu(fr_.norm(dim=-1)-MU*fn)**2).sum(1).mean()*200
        l['力の大きさ']=(fn**2).sum(1).mean()*.05+((F[1:]-F[:-1])**2).sum((1,2)).mean()*.02
        l['範囲']=(torch.relu(m.lo-Q)**2+torch.relu(Q-m.hi)**2).sum(1).mean()*300
        for i,j in zip(hp,kn): l['範囲']=l['範囲']+(torch.relu(Q[:,i]-79*D-.42*Q[:,j])**2).mean()*200
        l['重なり']=selfhit(B,Rw,pw).mean()*4e3
        # 関節の力：その先の体節の勢いの変化と床の力から
        rs=(r-c[:,None]); acc=torch.cat([r[1:2]-r[:1],r[2:]-2*r[1:-1]+r[:-2],r[-2:-1]-r[-1:]])/dt**2+torch.tensor([0,G,0.]); Hs=torch.einsum('tsab,tsb->tsa',Iw,w); dH=torch.cat([Hs[:1],Hs[1:]-Hs[:-1],-Hs[-1:]])/dt
        tq=torque(B,m,Rw,pw,r,acc,dH,X,fw*W)*mk[:,None]; l['関節']=((tq/m.tm)**2).sum(1).mean()*task.get('tq',.06)+(torch.relu(tq.abs()/m.tm-1)**2).sum(1).mean()*1.5
        qe=torch.cat([q,q[:2]]) if cyc else q; be=torch.cat([b,b[:2]]) if cyc else b; ddq=(qe[2:]-2*qe[1:-1]+qe[:-2]); ddb=(be[2:]-2*be[1:-1]+be[:-2]); l['滑らか']=(ddq**2).sum(1).mean()*task.get('smooth',1.2)+(ddb[:,3:]**2).sum(1).mean()*task.get('smb',0.)
        l['手がかり']=(((Q-guess)*wg)**2).sum(1).mean()*(.5*(1-u)+task.get('keep',.05))+((S-gb)[:,3:]**2).sum(1).mean()*(1*(1-ph)+.02)+((S-gb)[:,:3]**2).sum(1).mean()*(task.get('tie',3.)*(1-ph)+.02)
        ctx.update(bend=bd,Q=Q,S=S,X=X,h=h,fn=fn,ft=ft,vp=vp,c=c,pw=pw,Rw=Rw,u=u,ph=ph,a=a,guess=guess); l.update(task['goal'](ctx))
        loss=sum(l.values()); opt.zero_grad(); loss.backward(); torch.nn.utils.clip_grad_norm_([q,b],5.); opt.step()
        if log and(it%500==0 or it==iters-1): print(it,round(float(loss),3),' '.join(f'{k}:{float(x.detach()):.3f}' for k,x in l.items()),flush=True)
    with torch.no_grad(): Q,S=bas@q,bas@b; Rw,pw=m.fk(Q,S[:,:3],S[:,3:])
    F=F0; F=F[fi] if cyc else F; q,b=E_@q.detach(),E_@b.detach()   # 書き出すのは、ならした後の節
    return B,m,dict(**({} if bd is None else dict(bend=bd.detach().numpy())),q=q.numpy(),b=b.numpy(),F=F.detach().numpy(),Q=Q.numpy(),S=S.numpy(),t=tt,Rw=Rw.numpy(),pw=pw.numpy(),tq=tq.detach().numpy()),dt
_sub={}
def torque(B,m,Rw,pw,r,acc,dH,X,f):
    """それぞれの自由度の軸まわりに、筋肉が出すべき力（Nm）"""
    key=id(m)
    if key not in _sub:
        anc=[set() for _ in B.names]
        for i,p in enumerate(B.parent): anc[i]=(anc[p]|{i}) if p>=0 else {i}
        js=[B.ix[j] for _,j,_,_ in m.map]; _sub[key]=(js,torch.tensor([[float(j in anc[s]) for s in B.si] for j in js]),torch.tensor([[float(j in anc[d]) for d in B.dom[B.pt]] for j in js]))
    js,Ms,Mp=_sub[key]; ma=acc*B.m[None,:,None]; pj=pw[:,js]   # [T,J,3]
    Fs=torch.einsum('js,tsa->tja',Ms,ma); N=torch.einsum('js,tsa->tja',Ms,torch.cross(r,ma,dim=-1)+dH)-torch.cross(pj,Fs,dim=-1); Fp=torch.einsum('jp,tpa->tja',Mp,f); N=N-torch.einsum('jp,tpa->tja',Mp,torch.cross(X,f,dim=-1))+torch.cross(pj,Fp,dim=-1)
    ax=torch.tensor([{'x':[1.,0,0],'y':[0,1.,0],'z':[0,0,1.]}[a] for _,_,a,_ in m.map]); t=(torch.einsum('tjab,ja->tjb',Rw[:,js].transpose(-1,-2).transpose(-1,-2).transpose(-1,-2),ax)*N).sum(-1)
    sg=torch.tensor([float(s) for *_,s in m.map]); o=torch.zeros(t.shape[0],len(m.cols)); n=torch.bincount(torch.tensor([i for i,*_ in m.map]),minlength=len(m.cols)).float()
    return o.index_add(1,torch.tensor([i for i,*_ in m.map]),t*sg)/n
def report(B,Rw,pw,dt,B2=None,task={},bd=None):
    B2=B2 or Body(600); sl=slice(2,-2) if task.get('cyc') or task.get('free') else slice(None); r=analyse(B2,torch.tensor(Rw),torch.tensor(pw),dt,ext=task.get('ext'),scene=task.get('scene') if bd is None else {**task['scene'],'bend':bd},smooth=task.get('asm',.03)); u=r['unsup'][sl]; r['pen']=r['pen'][sl]; return r,'床で出せない力 平均%.2f 最大%.2f 0.1超%d%% 沈み%.1fcm'%(u.mean(),u.max(),100*(u>.1).mean(),r['pen'].max()*100)
def grip(g,sp,sx,sd):
    """手の形。g 0＝開いて床をおさえる手, 0.35＝力の抜けた手, 1＝軽いこぶし。sp＝指の開き（度）。小指ほど深く曲がり、親指は握ると人さし指の側へ寄る"""
    R={}; z=lambda a:torch.zeros_like(g)+a
    for i in range(1,5):
        k=.82+.09*i; R[f'f{i}a{sd}']=rot('z',sx*(2.5-i)*sp*D)@rot('x',-g*72*k*D); R[f'f{i}b{sd}']=rot('x',-(g*(118-28*g)*k).clamp(max=100)*D)
    R['f0a'+sd]=rot('x',-(12+26*g)*D)@rot('z',sx*(38-42*g)*D)@rot('y',sx*(-58*g)*D); R['f0b'+sd]=rot('x',-(4+62*g)*D); return R
def hands(task,B,m,Q,R,bp,bR,fps,dur):
    """手の演技：手の形・手のひらの向き・手首。task['hand']＝[(時刻, 握り, 指の開き, 前腕のひねりの足し分, 手首の曲げの足し分)]。
    手は体重の約1%なので力学の解には含めず、解いた後に重ねる（重ねた後に床の力を検査し直す）。床をおさえている間は、解いた向きのまま手を開く"""
    from scipy.ndimage import gaussian_filter1d as gf; from scipy.interpolate import PchipInterpolator as P
    T0=task.get('t0',0.); T=len(Q); t=np.arange(T)/fps-T0; Rw,pw=B.fk(R,bp,bR); hh=B.points(Rw,pw); hh=(hh[:,:,1]-support(hh,task.get('scene'))).numpy(); R=dict(R); ten=lambda a:torch.tensor(np.asarray(a),dtype=torch.float32)
    for sd,sx,lag,amp in(('L',1,0,1),('R',-1,.03,.9)):     # 右手はわずかに遅れ、握りも少し浅い（左右がそろいすぎると作り物に見える）
        K=task.get('hand'+sd) or task['hand']; f=P([k[0] for k in K],np.array([k[1:] for k in K],float)); v=f(np.clip(t-lag,0,dur))
        on=[i for i,n in enumerate(B.ptn) if n[-1]==sd and(n[:-1]=='wr' or(n[0]=='f' and n[:2]!='fr'))]; w=gf(np.clip((hh[:,on].min(1)-.012)/.10,0,1),.06*fps)
        R.update(grip(ten(v[:,0]*amp*w),ten(v[:,1]*w+9*(1-w)),sx,sd))
        for b,c in(('fr',2),('wr',3)):
            q_=next(i for i,j,a,_ in m.map if j==b+sd and a==DOF[b][1]); lo,hi=DOF[b][4],DOF[b][5]; q=Q[:,q_]/D; M_=rot(DOF[b][1],DOF[b][2 if sd=='L' else 3]*(torch.where(ten(w)>.02,(q+ten(v[:,c]*w)).clamp(lo,hi),q))*D)
            if b=='wr':
                z_=next((i for i,j,a,_ in m.map if j==b+sd and a=='z'),None)
                if z_ is not None: M_=M_@rot('z',DOF['wrZ'][2 if sd=='L' else 3]*Q[:,z_])
            R[b+sd]=M_
    return R
EYE=(0.,.075,.085)   # 頭の関節から見た、両目の間の点（実物 m）
def gaze(task,pw,Rw,ix,t):
    """(目の点, 見る点, 顔の向き)。task['look']＝[(時刻, 高さ, 前後, 自分のへそを見る割合)]"""
    from scipy.interpolate import PchipInterpolator as P
    L=task['look']; v=torch.tensor(P([k[0] for k in L],np.array([k[1:] for k in L],float))(np.clip(np.asarray(t),L[0][0],L[-1][0])),dtype=torch.float32)
    h=ix['head']; e=pw[:,h]+Rw[:,h]@torch.tensor(EYE); nv=pw[:,ix['spine']]+Rw[:,ix['spine']]@torch.tensor([0.,0.,.09]); a=torch.stack([v[:,0]*0,v[:,0],v[:,1]],1); w=v[:,2:3]; return e,a*(1-w)+nv*w,Rw[:,h,:,2]
def ring(b,fps):
    """足が離れた後の板の揺れ（絵のため）。17Hz・減衰比0.11（踏切板の打撃試験 doi:10.3390/pr13082573 の周期0.058秒・ζ=0.114）"""
    b=np.array(b,float); on=np.nonzero(b>.002)[0]
    if len(on): i=on[-1]+1; t=np.arange(len(b)-i)/fps; w=2*np.pi*17.3; b[i:]=-.010*np.exp(-.114*w*t)*np.sin(w*t)
    return np.round(b,4).tolist()
def export(task,path,o,name,fps=60):
    """人形の座標（実物の scale 倍）で、全関節の向きと体の原点を JSON に書く。重心・床の力も添える（比較ページで表示する）"""
    import json; from scipy.spatial.transform import Rotation as Ro
    B=Body(600); m=Model(B,task['cols']); dur=task['dur']*task.get('rep',1); T=int(round(dur*fps))+1; K=len(o['q'])
    if 'bend' in o: task={**task,'scene':{**task['scene'],'bend':np.interp(np.arange(T)/fps,o['t'],o['bend']).astype(np.float32)}}
    a,z=(6,6) if task.get('cyc') else (round(.05*fps),0) if task.get('free') else (0,0)     # 動いている端は、速さの計算が乱れるので余分に作って切り落とす
    if task.get('cyc'): T+=a+z
    bas=curve(task,T,K,(np.arange(T)-(a if task.get('cyc') else 0))/fps); Q,S=bas@torch.tensor(o['q']),bas@torch.tensor(o['b']); R=m.R(Q); bR=rot('y',S[:,4])@rot('x',S[:,3])@rot('z',S[:,5]); bp=S[:,:3]-bR@B.off[0]; Rw,pw=B.fk(R,bp,bR)
    R=hands(task,B,m,Q,R,bp,bR,fps,dur); Rw,pw=B.fk(R,bp,bR); r=analyse(B,Rw,pw,1/fps,task.get('scene'),ext=task.get('ext'),smooth=task.get('asm',.03))
    quat=lambda M:Ro.from_matrix(M.numpy()).as_quat(); qs={n:quat(M) for n,M in R.items()}; names=list(qs); q=np.stack([qs[n] for n in names]+[quat(bR)],1)
    for t in range(1,T): f=(q[t]*q[t-1]).sum(-1)<0; q[t][f]*=-1
    lk=None
    if 'look' in task: ey,tg,_=gaze(task,pw,Rw,B.ix,np.arange(T)/fps-task.get('t0',0.)); lk=np.round(np.c_[ey.numpy(),tg.numpy()][a:T-z]*B.k,3)
    e=T-z; T=e-a; q,bp=q[a:e],bp[a:e]; r={k:r[k][a:e] for k in('c','cop','F','unsup')}; dur=(T-1)/fps if a else dur
    json.dump(dict(name=name,n=T,dur=dur,fps=fps,names=names,q=np.round(q,4).reshape(-1).tolist(),p=np.round(bp.numpy()*B.k,4).reshape(-1).tolist(),com=np.round(r['c']*B.k,3).tolist(),cop=[None if np.isnan(c[0]) else np.round(c*B.k,3).tolist() for c in r['cop']],F=np.round(r['F'],2).tolist(),unsup=np.round(r['unsup'],2).tolist(),**({'scene':{k:(ring(v[a:e],fps) if k=='bend' else v) for k,v in task['scene'].items()}} if task.get('scene') else {}),**({'rope':task['rope']} if task.get('rope') else {}),**({'ball':task['ball'](B.k)} if task.get('ball') else {}),**({'eye':lk.reshape(-1).tolist()} if lk is not None else {})),open(path,'w'),ensure_ascii=False,separators=(',',':'))
if __name__=='__main__':
    import tasks; B,m,o,dt=solve(tasks.TASKS[sys.argv[1]],int(sys.argv[3]) if len(sys.argv)>3 else 3000,init=dict(np.load(os.environ['INIT'])) if os.environ.get('INIT') else None); T_=tasks.TASKS[sys.argv[1]]; r,msg=report(B,o['Rw'],o['pw'],dt,task=tasks.TASKS[sys.argv[1]],bd=o.get('bend')); print(msg); np.savez(sys.argv[2],dt=dt,cols=m.cols,**o); export(T_,sys.argv[2].replace('.npz','.json'),o,T_.get('name',sys.argv[1]))
