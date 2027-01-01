"""子どもの体形（Anny、Apache 2.0）を、人形の骨組み（lib/mannequin.js と同じ関節名）に付け替える。
座標は three.js に合わせる：x=本人の左、y=上、z=前。大きさは気をつけの姿勢で身長1.6（画面で今の人形と並べるため。実寸は meta.realHeight）。"""
import numpy as np, torch, anny
from anny.shape_distribution import SimpleShapeDistribution
import scipy.sparse as sp

AGE, HEIGHT_M, MASS_KG = 8.5, 1.28, 27.6     # 小3くらい。8歳の平均（2024年度：男128.5・女127.7cm、27.6〜27.9kg）
CHAIN = [('pelvis',None),('spine','pelvis'),('spine2','spine'),('chest','spine2'),('neck','chest'),('head','neck')]
def chain_side(k):
    c=[('cl'+k,'chest'),('sh'+k,'cl'+k),('el'+k,'sh'+k),('fr'+k,'el'+k),('wr'+k,'fr'+k)]
    for i in range(5): c+=[(f'f{i}a{k}','wr'+k),(f'f{i}b{k}',f'f{i}a{k}')]
    return c+[('hp'+k,'pelvis'),('kn'+k,'hp'+k),('an'+k,'kn'+k),('to'+k,'an'+k),('shT'+k,'cl'+k),('frT'+k,'el'+k),('hpT'+k,'pelvis'),('sc'+k,'cl'+k)]   # sc＝肩甲骨。肩の関節を中心に回る
TREE = CHAIN+chain_side('R')+chain_side('L')
NAMES=[a for a,_ in TREE]; IDX={n:i for i,n in enumerate(NAMES)}
nrm=lambda v:v/np.linalg.norm(v)

def volume(v,f):
    a,b,c=v[f[:,0]],v[f[:,1]],v[f[:,2]]; return float(np.einsum('ij,ij->i',a,np.cross(b,c)).sum()/6)

def generate():
    m=anny.Anny(local_changes="default").to(dtype=torch.float64); d=SimpleShapeDistribution(m); t=lambda x:torch.tensor([x],dtype=torch.float64)
    age=d.morphological_age_mapping.morphological_to_anny_age(t(AGE)); base={}
    for n in ['height','weight','muscle','proportions']:
        base[n]=sum(getattr(d,f'{s}_conditional_{n}_distribution').get_torch_distribution(age).mean for s in ('boys','girls'))/2
    f=m.faces.numpy()
    def run(h,w):
        k=dict(base,age=age,gender=t(.5),height=t(h),weight=t(w)); o=m(phenotype_kwargs=k); return o['rest_vertices'][0].numpy(),o['rest_bone_heads'][0].numpy()
    # 身長を二分法で合わせ、その身長で体重（体積×1.03）を合わせる
    w=float(base['weight'])
    for _ in range(3):
        lo,hi=0.,1.
        for _ in range(22):
            h=(lo+hi)/2; v,_b=run(h,w); lo,hi=(h,hi) if np.ptp(v[:,2])<HEIGHT_M else (lo,h)
        lo,hi=0.,1.
        for _ in range(22):
            w=(lo+hi)/2; v,_b=run(h,w); lo,hi=(w,hi) if abs(volume(v,f))*1030<MASS_KG else (lo,w)
    v,b=run(h,w); conv=lambda a:np.stack([a[:,0],a[:,2],-a[:,1]],1)
    info=dict(height=float(np.ptp(v[:,2])),mass=abs(volume(v,f))*1030)
    from anny.face_segmentation import get_face_segmentation_mask as seg
    info['cavity']=np.asarray(seg(m,['mouth_cavity','eye_cavity.R','eye_cavity.L','tongue']))
    lab=list(m.bone_labels); return conv(v),f.astype(int),{n:conv(b)[i] for i,n in enumerate(lab)},lab,m.vertex_bone_indices.numpy(),m.vertex_bone_weights.numpy(),info

def jmap(n):
    s=n[-1] if n.endswith(('.L','.R')) else ''; b=n.split('.')[0]
    if b in('root','pelvis','spine05'): return 'pelvis'
    if b in('spine04','spine03'): return 'spine'
    if b=='spine02': return 'spine2'
    if b=='spine01': return 'chest'
    if b.startswith('neck'): return 'neck'
    if b in('head','eye'): return 'head'
    if b in('clavicle','shoulder01'): return 'cl'+s
    if b.startswith('finger'): i,p=int(b[6])-1,int(b[8]); return f"f{i}{'a' if p==1 else 'b'}{s}"
    if b.startswith('toe'): return 'to'+s
    return {'upperarm01':'shT','upperarm02':'sh','lowerarm01':'frT','lowerarm02':'fr','wrist':'wr','upperleg01':'hpT','upperleg02':'hp','lowerleg01':'kn','lowerleg02':'kn','foot':'an'}.get(b,'wr')+s

def frames(B):
    """関節の位置と、書き出した姿勢での向き。左を作って右は鏡に映す。B は骨の根元の位置（左右対称）"""
    P,R={},{}
    I=np.eye(3)
    for j,b in [('pelvis',None),('spine','spine04'),('spine2','spine02'),('chest','spine01'),('neck','neck01'),('head','head')]:
        P[j]=(B['upperleg01.L']*[0,1,1] if b is None else B[b]*[0,1,1]); R[j]=I
    k='L'; g=lambda n:B[n+'.L']
    def basis(Y,Z): Y=nrm(Y); Z=nrm(Z-Y*Z.dot(Y)); return np.stack([np.cross(Y,Z),Y,Z],1)
    sh,el,wr=g('upperarm01'),g('lowerarm01'),g('wrist'); fore=wr-el
    P['clL']=g('clavicle'); R['clL']=I
    P['shL']=sh; R['shL']=basis(sh-el,fore)
    P['elL']=el; X=R['shL'][:,0]; Y=nrm(el-wr); R['elL']=np.stack([X,Y,np.cross(X,Y)],1)
    idx,pnk,mid=g('finger2-1')-wr,g('finger5-1')-wr,(g('finger3-1')+g('finger4-1'))/2-wr
    palm=nrm(np.cross(pnk,idx))
    P['frL']=el; R['frL']=basis(el-wr,palm); P['wrL']=wr; R['wrL']=basis(-mid,palm)
    for i in range(5):
        a,b,c=g(f'finger{i+1}-1'),g(f'finger{i+1}-2'),g(f'finger{i+1}-3')
        P[f'f{i}aL']=a; R[f'f{i}aL']=basis(a-b,palm); P[f'f{i}bL']=b; R[f'f{i}bL']=basis(b-c,palm)
    hp,kn,an=g('upperleg01'),g('lowerleg01'),g('foot')
    P['hpL']=hp; R['hpL']=basis(hp-kn,np.array([0,0,1.])); P['knL']=kn; R['knL']=basis(kn-an,np.array([0,0,1.]))
    toes=np.mean([g(f'toe{i}-1') for i in(1,2,3)],0); fd=(toes-an)*[1,0,1]; P['anL']=an; R['anL']=basis(np.array([0,1.,0]),fd); P['toL']=toes; R['toL']=R['anL']
    for a,b in(('shT','sh'),('hpT','hp')): P[a+'L']=P[b+'L']; R[a+'L']=R[b+'L']
    P['scL']=P['shL']; R['scL']=I; P['frTL']=el; R['frTL']=R['elL']
    M=np.diag([-1.,1,1])
    for n in list(P):
        if n.endswith('L'): P[n[:-1]+'R']=M@P[n]; R[n[:-1]+'R']=M@R[n]@M
    return P,R

def weights(lab,vi,vw,n):
    W=np.zeros((n,len(NAMES))); mp=np.array([IDX[jmap(x)] for x in lab])
    for c in range(vi.shape[1]): np.add.at(W,(np.arange(n),mp[vi[:,c]]),vw[:,c])
    return W/W.sum(1,keepdims=True)

def normals(v,f):
    n=np.zeros_like(v); fn=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])
    for i in range(3): np.add.at(n,f[:,i],fn)
    return n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
def lap(f,n):
    e=np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]); A=sp.coo_matrix((np.ones(len(e)*2),(np.r_[e[:,0],e[:,1]],np.r_[e[:,1],e[:,0]])),(n,n)).tocsr(); A.data[:]=1
    return sp.diags(1/np.maximum(np.asarray(A.sum(1)).ravel(),1))@A

def zero_pose(v,W,P,R,Pz):
    """気をつけの姿勢（すべての関節が0度）の頂点。Pz は0度の時の関節の位置"""
    out=np.zeros_like(v)
    for n,i in IDX.items():
        w=W[:,i]; k=w>0
        if k.any(): out[k]+=w[k,None]*((v[k]-P[n])@R[n]+Pz[n])
    return out
def zero_positions(P,R):
    off,Pz={},{}
    for n,p in TREE:
        off[n]=np.zeros(3) if p is None else R[p].T@(P[n]-P[p]); Pz[n]=off[n] if p is None else Pz[p]+off[n]
    return off,Pz
