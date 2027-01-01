"""大人の骨・筋肉（BodyParts3D 4.0、CC BY 4.0、DBCLS）を、関節どうし・皮膚の断面どうしを対応させて子どもの体に合わせる。
結果は「大人の形をもとにした近似」。子どもの骨端・頭蓋の比率・筋の付き方は再現していない。"""
import json, re, numpy as np
from scipy.spatial import cKDTree
import fast_simplification as fs
from body import *

class Atlas:
    def __init__(s,root):
        s.a=json.load(open(f'{root}/models/atlas.json')); s.b=[open(f'{root}/{c["url"]}','rb').read() for c in s.a['chunks']]; s.by={}
        for p in s.a['parts']: s.by.setdefault(p['name'],[]).append(p)
    def get(s,name):
        V,F,n=[],[],0
        for p in s.by[name]:
            b=s.b[p['chunk']]; V.append(np.frombuffer(b,'<f4',p['vertexCount']*3,p['positions']).reshape(-1,3).astype(float)); F.append(np.frombuffer(b,'<u4',p['indexCount'],p['indices']).reshape(-1,3).astype(int)+n); n+=len(V[-1])
        return np.concatenate(V),np.concatenate(F)

def sphere(p):
    A=np.c_[2*p,np.ones(len(p))]; x=np.linalg.lstsq(A,(p**2).sum(1),rcond=None)[0]; return x[:3]
ORD=['First','Second','Third','Fourth','Fifth','Sixth','Seventh','Eighth','Ninth','Tenth','Eleventh','Twelfth']
T=lambda i:f'{ORD[i-1]} thoracic vertebra'; Lb=lambda i:f'{ORD[i-1]} lumbar vertebra'
C=lambda i:'Atlas' if i==1 else 'Axis' if i==2 else f'{ORD[i-1]} cervical vertebra'
disk=lambda s:f'Intervertebral disk of {s.lower()}'
FING=['thumb','index finger','middle finger','ring finger','little finger']

def bones_of():
    S={'pelvis':['Left hip bone','Sacrum'],'spine':[Lb(i) for i in range(1,6)],'spine2':[T(i) for i in range(8,13)],
       'chest':[T(i) for i in range(1,8)]+['Manubrium','Body of sternum','Xiphoid process']+[f'Left {o.lower()} rib' for o in ORD]+[f'Left {o.lower()} costal cartilage' for o in ORD[:7]],
       'neck':[C(i) for i in range(2,8)],'head':['Atlas','Frontal bone','Occipital bone','Sphenoid bone','Ethmoid','Mandible','Vomer']+[f'Left {n}' for n in ('temporal bone','parietal bone','maxilla','zygomatic bone','nasal bone','palatine bone')],
       'clL':['Left clavicle','Left scapula'],'shL':['Left humerus'],'elL':['Left ulna'],'frL':['Left radius'],
       'wrL':[f'Left {n}' for n in('scaphoid','lunate','triquetral','pisiform','trapezium','trapezoid','capitate','hamate')]+[f'Left {o.lower()} metacarpal bone' for o in ORD[:5]],
       'hpL':['Left femur'],'knL':['Left tibia','Left fibula','Left patella'],
       'anL':['Left calcaneus','Left talus','Navicular bone of left foot','Left cuboid bone']+[f'Left {n} cuneiform bone' for n in('medial','intermediate','lateral')]+[f'Left {o.lower()} metatarsal bone' for o in ORD[:5]],
       'toL':[f'{p} phalanx of left {t} toe' for p in('Proximal','Middle','Distal') for t in('big','second','third','fourth','little')]}
    for i,n in enumerate(FING): S[f'f{i}aL']=[f'Proximal phalanx of left {n}']; S[f'f{i}bL']=[f'Middle phalanx of left {n}',f'Distal phalanx of left {n}']
    return S
# 皮膚のすぐ下で見え、動きの説明に使う主な筋肉（名前, 日本語, つながる体節）
TR=['spine','spine2','chest']
MUS=[(['Left gluteus maximus'],'大殿筋',['pelvis','hpL']),(['Left gluteus medius'],'中殿筋',['pelvis','hpL']),(['Left iliotibial tract'],'腸脛靱帯',['pelvis','hpL','knL']),
 (['Left rectus femoris'],'大腿直筋',['pelvis','hpL','knL']),(['Left vastus lateralis'],'外側広筋',['hpL','knL']),(['Left vastus medialis'],'内側広筋',['hpL','knL']),(['Left vastus intermedius'],'中間広筋',['hpL','knL']),
 (['Left sartorius'],'縫工筋',['pelvis','hpL','knL']),(['Left gracilis'],'薄筋',['pelvis','hpL','knL']),(['Left adductor longus'],'長内転筋',['pelvis','hpL']),(['Left adductor magnus'],'大内転筋',['pelvis','hpL']),
 (['Left psoas major'],'大腰筋',['spine','pelvis','hpL']),(['Left iliacus'],'腸骨筋',['pelvis','hpL']),
 (['Long head of left biceps femoris'],'大腿二頭筋',['pelvis','hpL','knL']),(['Left semitendinosus'],'半腱様筋',['pelvis','hpL','knL']),(['Left semimembranosus'],'半膜様筋',['pelvis','hpL','knL']),
 (['Medial head of left gastrocnemius'],'腓腹筋内側頭',['hpL','knL','anL']),(['Lateral head of left gastrocnemius'],'腓腹筋外側頭',['hpL','knL','anL']),(['Left soleus'],'ヒラメ筋',['knL','anL']),(['Left tibialis anterior'],'前脛骨筋',['knL','anL']),(['Left fibularis longus'],'長腓骨筋',['knL','anL']),(['Left extensor digitorum longus'],'長趾伸筋',['knL','anL']),
 (['Clavicular part of left deltoid','Acromial part of left deltoid'],'三角筋',['clL','shL']),
 (['Clavicular part of left pectoralis major','Abdominal part of left pectoralis major'],'大胸筋',['chest','clL','shL']),
 (['Long head of left biceps brachii'],'上腕二頭筋',['clL','shL','elL','frL']),(['Left brachialis'],'上腕筋',['shL','elL']),
 (['Long head of left triceps brachii'],'上腕三頭筋長頭',['clL','shL','elL']),(['Lateral head of left triceps brachii'],'上腕三頭筋外側頭',['shL','elL']),(['Medial head of left triceps brachii'],'上腕三頭筋内側頭',['shL','elL']),
 (['Left brachioradialis'],'腕橈骨筋',['shL','elL','frL']),(['Left flexor carpi radialis'],'橈側手根屈筋',['shL','elL','frL','wrL']),(['Left flexor digitorum superficialis'],'浅指屈筋',['shL','elL','frL','wrL']),(['Left extensor digitorum'],'総指伸筋',['shL','elL','frL','wrL']),(['Left extensor carpi ulnaris'],'尺側手根伸筋',['shL','elL','frL','wrL']),
 (['Descending part of left trapezius','Ascending part of left trapezius'],'僧帽筋',['spine2','chest','neck','head','clL']),
 (['Left infraspinatus muscle'],'棘下筋',['clL','shL']),(['Left teres major'],'大円筋',['clL','shL']),(['Left rhomboid major'],'菱形筋',['chest','clL']),
 (['Left external oblique'],'外腹斜筋',['pelvis']+TR),(['Left serratus anterior'],'前鋸筋',['chest','clL']),
 (['Left longissimus thoracis'],'最長筋',['pelvis']+TR),(['Left iliocostalis lumborum'],'腸肋筋',['pelvis']+TR),
 (['Left sternocleidomastoid'],'胸鎖乳突筋',['chest','clL','head']),(['Left splenius capitis'],'頭板状筋',['chest','neck','head'])]

def adult_joints(A):
    P={}; g=lambda n:A.get(n)[0]; mid=lambda n:g(n).mean(0)*[0,1,1]
    f=g('Left femur'); top=f[f[:,1]>f[:,1].max()-.045]; P['hpL']=sphere(top[top[:,0]<top[:,0].min()+.03])
    lo=f[f[:,1]<f[:,1].min()+.03]; P['knL']=(lo.min(0)+lo.max(0))/2
    t=g('Left talus'); tp=t[t[:,1]>t[:,1].max()-.012]; P['anL']=tp.mean(0)-[0,.008,0]
    m=np.array([(lambda q:q[q[:,2]>q[:,2].max()-.012].mean(0))(g(f'Left {o.lower()} metatarsal bone')) for o in ORD[:3]]); P['toL']=m.mean(0)
    h=g('Left humerus'); top=h[h[:,1]>h[:,1].max()-.035]; P['shL']=sphere(top[top[:,0]<np.median(top[:,0])])
    lo=h[h[:,1]<h[:,1].min()+.02]; P['elL']=(lo.min(0)+lo.max(0))/2; P['frL']=P['elL']
    P['wrL']=np.mean([g(f'Left {n}').mean(0) for n in('scaphoid','lunate')],0)
    c=g('Left clavicle'); P['clL']=c[c[:,0]<c[:,0].min()+.015].mean(0)
    P['spine']=mid(disk(Lb(5))); P['spine2']=(mid(T(12))+mid(Lb(1)))/2+[0,0,.02]; P['chest']=mid(disk(T(7))); P['neck']=mid(disk(C(7)))
    o=g('Atlas'); P['head']=(o.min(0)+o.max(0))/2*[0,0,1]+[0,o[:,1].max(),0]; P['pelvis']=P['hpL']*[0,1,1]
    def ends(n,ref):
        v=g(n); c=v.mean(0); ax=np.linalg.svd(v-c,full_matrices=False)[2][0]; s=(v-c)@ax; e=[c+ax*s.min(),c+ax*s.max()]; return sorted(e,key=lambda p:np.linalg.norm(p-ref))
    tip={}
    for i,n in enumerate(FING):
        mc=ends(f'Left {ORD[i].lower()} metacarpal bone',P['wrL'])[1]; P[f'f{i}aL'],e=ends(f'Proximal phalanx of left {n}',mc); P[f'f{i}bL']=e; tip[i]=ends(f'Distal phalanx of left {n}',e)[1]
    return P,tip
def adult_frames(P,tip):
    R={n:np.eye(3) for n in('pelvis','spine','spine2','chest','neck','head','clL')}
    def basis(Y,Z): Y=nrm(Y); Z=nrm(Z-Y*Z.dot(Y)); return np.stack([np.cross(Y,Z),Y,Z],1)
    fw=np.array([0,0,1.]); w=P['wrL']; idx,pnk=P['f1aL']-w,P['f4aL']-w; palm=nrm(np.cross(pnk,idx)); mid=(P['f2aL']+P['f3aL'])/2-w
    R['shL']=basis(P['shL']-P['elL'],fw); R['elL']=basis(P['elL']-w,fw); R['frL']=basis(P['elL']-w,palm); R['wrL']=basis(-mid,palm)
    for i in range(5): R[f'f{i}aL']=basis(P[f'f{i}aL']-P[f'f{i}bL'],palm); R[f'f{i}bL']=basis(P[f'f{i}bL']-tip[i],palm)
    R['hpL']=basis(P['hpL']-P['knL'],fw); R['knL']=basis(P['knL']-P['anL'],fw); fd=(P['toL']-P['anL'])*[1,0,1]; R['anL']=R['toL']=basis(np.array([0,1.,0]),fd)
    return R

def section(loc,L,ts):
    """体節に沿った断面の中心と半幅（x,z）"""
    out=[]
    for t in ts:
        k=np.abs(-loc[:,1]/L-t)<.06; q=loc[k][:,[0,2]]; lo,hi=q.min(0),q.max(0); out.append(np.r_[(lo+hi)/2,(hi-lo)/2])
    return np.array(out)
