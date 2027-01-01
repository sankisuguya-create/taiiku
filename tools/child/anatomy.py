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
        V,F=np.concatenate(V),np.concatenate(F); _,i,j=np.unique(np.round(V,6),axis=0,return_index=True,return_inverse=True); F=j.ravel()[F]; F=F[(F[:,0]!=F[:,1])&(F[:,1]!=F[:,2])&(F[:,0]!=F[:,2])]   # 法線のために割れた頂点を溶接する
        return V[i],F

def sphere(p):
    A=np.c_[2*p,np.ones(len(p))]; x=np.linalg.lstsq(A,(p**2).sum(1),rcond=None)[0]; return x[:3]
ORD=['First','Second','Third','Fourth','Fifth','Sixth','Seventh','Eighth','Ninth','Tenth','Eleventh','Twelfth']
T=lambda i:f'{ORD[i-1]} thoracic vertebra'; Lb=lambda i:f'{ORD[i-1]} lumbar vertebra'
C=lambda i:'Atlas' if i==1 else 'Axis' if i==2 else f'{ORD[i-1]} cervical vertebra'
disk=lambda s:f'Intervertebral disk of {s.lower()}'
FING=['thumb','index finger','middle finger','ring finger','little finger']

def bones_of():
    S={'pelvis':['Left hip bone','Sacrum'],'spine':[Lb(i) for i in range(1,6)]+[disk(Lb(i)) for i in range(1,6)],'spine2':[T(i) for i in range(8,13)]+[disk(T(i)) for i in range(8,13)],
       'chest':[T(i) for i in range(1,8)]+[disk(T(i)) for i in range(1,8)]+['Manubrium','Body of sternum','Xiphoid process']+[f'Left {o.lower()} rib' for o in ORD]+[f'Left {o.lower()} costal cartilage' for o in ORD[:7]],
       'neck':['Hyoid bone','Thyroid cartilage','Cricoid cartilage']+[C(i) for i in range(2,8)]+[disk(C(i)) for i in range(3,8)]+[disk('Axis')],'head':['Atlas','Frontal bone','Occipital bone','Sphenoid bone','Ethmoid','Mandible','Vomer']+[f'Left {n}' for n in ('temporal bone','parietal bone','maxilla','zygomatic bone','nasal bone','palatine bone')]+[f'Left {a} {b}' for a in('upper','lower') for b in('central secondary incisor tooth','lateral secondary incisor tooth','secondary canine tooth','first secondary premolar tooth','second secondary premolar tooth','first secondary molar tooth')],
       'clL':['Left clavicle'],'scL':['Left scapula'],'shL':['Left humerus'],'elL':['Left ulna'],'frL':['Left radius'],
       'wrL':[f'Left {n}' for n in('scaphoid','lunate','triquetral','pisiform','trapezium','trapezoid','capitate','hamate')]+[f'Left {o.lower()} metacarpal bone' for o in ORD[1:5]],
       'hpL':['Left femur'],'knL':['Left tibia','Left fibula','Left patella'],
       'anL':['Left calcaneus','Left talus','Navicular bone of left foot','Left cuboid bone']+[f'Left {n} cuneiform bone' for n in('medial','intermediate','lateral')]+[f'Left {o.lower()} metatarsal bone' for o in ORD[:5]],
       'toL':[f'{p} phalanx of left {t} toe' for p in('Proximal','Middle','Distal') for t in('big','second','third','fourth','little')]}
    S['f0aL']=['Left first metacarpal bone']; S['f0bL']=['Proximal phalanx of left thumb','Distal phalanx of left thumb']   # 親指の付け根の関節は中手骨の根もと
    for i,n in enumerate(FING):
      if i: S[f'f{i}aL']=[f'Proximal phalanx of left {n}']; S[f'f{i}bL']=[f'Middle phalanx of left {n}',f'Distal phalanx of left {n}']
    return S
# 皮膚のすぐ下で見え、動きの説明に使う主な筋肉（名前, 日本語, つながる体節）
TR=['spine','spine2','chest']
MUS=[(['Left gluteus maximus'],'大殿筋',['pelvis','hpL']),(['Left gluteus medius'],'中殿筋',['pelvis','hpL']),(['Left iliotibial tract'],'腸脛靱帯',['pelvis','hpL','knL']),
 (['Left rectus femoris'],'大腿直筋',['pelvis','hpL','knL']),(['Left vastus lateralis'],'外側広筋',['hpL','knL']),(['Left vastus medialis'],'内側広筋',['hpL','knL']),(['Left vastus intermedius'],'中間広筋',['hpL','knL']),
 (['Left sartorius'],'縫工筋',['pelvis','hpL','knL']),(['Left gracilis'],'薄筋',['pelvis','hpL','knL']),(['Left adductor longus'],'長内転筋',['pelvis','hpL']),(['Left adductor magnus'],'大内転筋',['pelvis','hpL']),
 (['Left psoas major'],'大腰筋',['spine','pelvis','hpL']),(['Left iliacus'],'腸骨筋',['pelvis','hpL']),
 (['Long head of left biceps femoris'],'大腿二頭筋',['pelvis','hpL','knL']),(['Left semitendinosus'],'半腱様筋',['pelvis','hpL','knL']),(['Left semimembranosus'],'半膜様筋',['pelvis','hpL','knL']),
 (['Medial head of left gastrocnemius'],'腓腹筋内側頭',['hpL','knL','anL']),(['Lateral head of left gastrocnemius'],'腓腹筋外側頭',['hpL','knL','anL']),(['Left soleus'],'ヒラメ筋',['knL','anL']),(['Left tibialis anterior'],'前脛骨筋',['knL','anL']),(['Left fibularis longus'],'長腓骨筋',['knL','anL']),(['Left extensor digitorum longus'],'長趾伸筋',['knL','anL','toL']),
 (['Clavicular part of left deltoid','Acromial part of left deltoid','Spinal part of left deltoid'],'三角筋',['clL','scL','shL']),
 (['Clavicular part of left pectoralis major','Sternocostal part of left pectoralis major','Abdominal part of left pectoralis major'],'大胸筋',['chest','clL','scL','shL']),
 (['Long head of left biceps brachii'],'上腕二頭筋',['clL','scL','shL','elL','frL']),(['Left brachialis'],'上腕筋',['shL','elL']),
 (['Long head of left triceps brachii'],'上腕三頭筋長頭',['clL','scL','shL','elL']),(['Lateral head of left triceps brachii'],'上腕三頭筋外側頭',['shL','elL']),(['Medial head of left triceps brachii'],'上腕三頭筋内側頭',['shL','elL']),
 (['Left brachioradialis'],'腕橈骨筋',['shL','elL','frL']),(['Left flexor carpi radialis'],'橈側手根屈筋',['shL','elL','frL','wrL']),(['Left flexor digitorum superficialis'],'浅指屈筋',['shL','elL','frL','wrL']+[f'f{i}{c}L' for i in range(1,5) for c in 'ab']),(['Left extensor digitorum'],'総指伸筋',['shL','elL','frL','wrL']+[f'f{i}{c}L' for i in range(1,5) for c in 'ab']),(['Left extensor carpi ulnaris'],'尺側手根伸筋',['shL','elL','frL','wrL']),
 (['Descending part of left trapezius','Transverse part of left trapezius','Ascending part of left trapezius'],'僧帽筋',['spine2','chest','neck','head','clL','scL']),
 (['Left infraspinatus muscle'],'棘下筋',['clL','scL','shL']),(['Left teres major'],'大円筋',['clL','scL','shL']),(['Left rhomboid major'],'菱形筋',['chest','clL','scL']),
 (['Left tensor fasciae latae'],'大腿筋膜張筋',['pelvis','hpL']),(['Left calcaneal tendon'],'アキレス腱',['knL','anL']),
 (['Left external oblique'],'外腹斜筋',['pelvis']+TR),(['Left serratus anterior'],'前鋸筋',['chest','clL','scL']),
 (['Left longissimus thoracis'],'最長筋',['pelvis']+TR),(['Left iliocostalis lumborum'],'腸肋筋',['pelvis']+TR),
 (['Left sternocleidomastoid'],'胸鎖乳突筋',['chest','clL','scL','head']),(['Left splenius capitis'],'頭板状筋',['chest','neck','head']),
 # ---- 解剖図（Gray の図版・全身の筋の図）と見比べて足した筋 ----
 (['Left pectineus'],'恥骨筋',['pelvis','hpL']),(['Left adductor brevis'],'短内転筋',['pelvis','hpL']),(['Left obturator externus'],'外閉鎖筋',['pelvis','hpL']),(['Left quadratus femoris'],'大腿方形筋',['pelvis','hpL']),(['Left piriformis'],'梨状筋',['pelvis','hpL']),
 (['Short head of left biceps femoris'],'大腿二頭筋短頭',['hpL','knL']),(['Left popliteus'],'膝窩筋',['hpL','knL']),(['Left plantaris'],'足底筋',['hpL','knL','anL']),
 (['Left fibularis brevis'],'短腓骨筋',['knL','anL']),(['Left extensor hallucis longus'],'長母趾伸筋',['knL','anL','toL']),(['Left tibialis posterior'],'後脛骨筋',['knL','anL']),(['Left flexor digitorum longus'],'長趾屈筋',['knL','anL','toL']),(['Left flexor hallucis longus'],'長母趾屈筋',['knL','anL','toL']),
 (['Left abductor hallucis'],'母趾外転筋',['anL','toL']),(['Abductor digiti minimi of left foot'],'小趾外転筋',['anL','toL']),(['Left flexor digitorum brevis'],'短趾屈筋',['anL','toL']),(['Left extensor hallucis brevis'],'短母趾伸筋',['anL','toL']),
 (['Short head of left biceps brachii'],'上腕二頭筋短頭',['clL','scL','shL','elL','frL']),(['Left coracobrachialis'],'烏口腕筋',['clL','scL','shL']),(['Left supraspinatus'],'棘上筋',['clL','scL','shL']),(['Left teres minor'],'小円筋',['clL','scL','shL']),
 (['Left extensor carpi radialis longus'],'長橈側手根伸筋',['shL','elL','frL','wrL']),(['Left extensor carpi radialis brevis'],'短橈側手根伸筋',['shL','elL','frL','wrL']),(['Humeral head of left pronator teres','Ulnar head of left pronator teres'],'円回内筋',['shL','elL','frL']),
 (['Left palmaris longus'],'長掌筋',['shL','elL','frL','wrL']),(['Humeral head of left flexor carpi ulnaris','Ulnar head of left flexor carpi ulnaris'],'尺側手根屈筋',['shL','elL','wrL']),(['Left extensor digiti minimi'],'小指伸筋',['shL','elL','frL','wrL','f4aL','f4bL']),
 (['Left abductor pollicis longus'],'長母指外転筋',['elL','frL','wrL','f0aL']),(['Left extensor pollicis brevis'],'短母指伸筋',['elL','frL','wrL','f0aL','f0bL']),(['Left extensor pollicis longus'],'長母指伸筋',['elL','frL','wrL','f0aL','f0bL']),(['Left flexor pollicis longus'],'長母指屈筋',['elL','frL','wrL','f0aL','f0bL']),
 (['Left flexor digitorum profundus'],'深指屈筋',['elL','frL','wrL']+[f'f{i}{c}L' for i in range(1,5) for c in 'ab']),(['Left anconeus'],'肘筋',['shL','elL']),(['Left supinator'],'回外筋',['shL','elL','frL']),(['Left pronator quadratus'],'方形回内筋',['elL','frL']),
 (['Left abductor pollicis brevis'],'短母指外転筋',['wrL','f0aL','f0bL']),(['Superficial head of left flexor pollicis brevis'],'短母指屈筋',['wrL','f0aL','f0bL']),(['Left opponens pollicis'],'母指対立筋',['wrL','f0aL']),(['Oblique head of left adductor pollicis','Transverse head of left adductor pollicis'],'母指内転筋',['wrL','f0aL','f0bL']),
 (['Abductor digiti minimi of left hand'],'小指外転筋',['wrL','f4aL']),(['Flexor digiti minimi brevis of left hand'],'短小指屈筋',['wrL','f4aL']),(['Set of dorsal interossei of left hand'],'背側骨間筋',['wrL']+[f'f{i}aL' for i in range(1,5)]),(['Flexor retinaculum of left wrist'],'屈筋支帯（腱膜）',['wrL']),
 (['Left sternohyoid'],'胸骨舌骨筋',['chest','neck']),(['Left omohyoid'],'肩甲舌骨筋',['clL','scL','neck']),(['Left sternothyroid'],'胸骨甲状筋',['chest','neck']),(['Left digastric'],'顎二腹筋',['neck','head']),(['Left mylohyoid'],'顎舌骨筋',['neck','head']),
 (['Left scalenus anterior'],'前斜角筋',['chest','neck']),(['Left scalenus medius'],'中斜角筋',['chest','neck']),(['Left levator scapulae'],'肩甲挙筋',['neck','clL','scL']),(['Left semispinalis capitis'],'頭半棘筋',['chest','neck','head']),
 (['External intercostal muscle'],'外肋間筋',['chest'])]
SMALL={'恥骨筋','短内転筋','外閉鎖筋','大腿方形筋','梨状筋','膝窩筋','足底筋','母趾外転筋','小趾外転筋','短趾屈筋','短母趾伸筋','烏口腕筋','小円筋','短母指伸筋','肘筋','回外筋','方形回内筋','短母指外転筋','短母指屈筋','母指対立筋','母指内転筋','小指外転筋','短小指屈筋','屈筋支帯（腱膜）','胸骨甲状筋','顎二腹筋','顎舌骨筋','前斜角筋','中斜角筋'}

def adult_joints(A):
    P={}; g=lambda n:A.get(n)[0]; mid=lambda n:g(n).mean(0)*[0,1,1]
    f=g('Left femur'); top=f[f[:,1]>f[:,1].max()-.045]; P['hpL']=sphere(top[top[:,0]<top[:,0].min()+.03])
    lo=f[f[:,1]<f[:,1].min()+.03]; P['knL']=(lo.min(0)+lo.max(0))/2
    t=g('Left talus'); tp=t[t[:,1]>t[:,1].max()-.012]; P['anL']=tp.mean(0)-[0,.008,0]
    m=np.array([(lambda q:q[q[:,2]>q[:,2].max()-.012].mean(0))(g(f'Left {o.lower()} metatarsal bone')) for o in ORD[:3]]); P['toL']=m.mean(0)
    h=g('Left humerus'); top=h[h[:,1]>h[:,1].max()-.035]; P['shL']=sphere(top[top[:,0]<np.median(top[:,0])])
    lo=h[h[:,1]<h[:,1].min()+.02]; P['elL']=(lo.min(0)+lo.max(0))/2; P['frL']=P['elL']
    P['wrL']=np.mean([g(f'Left {n}').mean(0) for n in('scaphoid','lunate')],0)
    c=g('Left clavicle'); P['clL','scL']=c[c[:,0]<c[:,0].min()+.015].mean(0)
    P['spine']=mid(disk(Lb(5))); P['spine2']=(mid(T(12))+mid(Lb(1)))/2+[0,0,.02]; P['chest']=mid(disk(T(7))); P['neck']=mid(disk(C(7)))
    o=g('Atlas'); P['head']=(o.min(0)+o.max(0))/2*[0,0,1]+[0,o[:,1].max(),0]; P['pelvis']=P['hpL']*[0,1,1]
    def ends(n,ref):
        v=g(n); c=v.mean(0); ax=np.linalg.svd(v-c,full_matrices=False)[2][0]; s=(v-c)@ax; e=[c+ax*s.min(),c+ax*s.max()]; return sorted(e,key=lambda p:np.linalg.norm(p-ref))
    tip={}
    for i,n in enumerate(FING):
        if i==0: P['f0aL'],P['f0bL']=ends('Left first metacarpal bone',P['wrL']); tip[0]=ends('Distal phalanx of left thumb',P['f0bL'])[1]; continue
        mc=ends(f'Left {ORD[i].lower()} metacarpal bone',P['wrL'])[1]; P[f'f{i}aL'],e=ends(f'Proximal phalanx of left {n}',mc); P[f'f{i}bL']=e; tip[i]=ends(f'Distal phalanx of left {n}',e)[1]
    return P,tip
def adult_frames(P,tip):
    R={n:np.eye(3) for n in('pelvis','spine','spine2','chest','neck','head','clL','scL')}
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

# 骨端線（子どもの骨が伸びる所）。骨の長さに対する端からの割合は目安
PHYSIS={'Left femur':[('lo',.085)],'Left tibia':[('hi',.06),('lo',.05)],'Left fibula':[('hi',.055),('lo',.07)],'Left humerus':[('hi',.085),('lo',.045)],'Left radius':[('hi',.05),('lo',.07)],'Left ulna':[('lo',.05)]}
def split_physis(A,name,V,F,Pa,width=.0026):
    """骨を骨端線の上下の面で切り、色の番号（0=骨 2=骨端線）を付ける"""
    import trimesh
    a,b={'Left femur':('hpL','knL'),'Left tibia':('knL','anL'),'Left fibula':('knL','anL'),'Left humerus':('shL','elL'),'Left radius':('elL','wrL'),'Left ulna':('elL','wrL')}[name]; ax=nrm(Pa[a]-Pa[b]); t=V@ax; lo,hi=t.min(),t.max(); cuts=[]
    for e,r in PHYSIS[name]: c=(lo+(hi-lo)*r) if e=='lo' else hi-(hi-lo)*r; cuts.append((ax,c))
    if name=='Left femur': h=Pa['hpL']; d=nrm(np.array([.78,-.60,0])); cuts.append((d,(h@d)+.010))
    def cut(m,n,c): return [trimesh.intersections.slice_mesh_plane(m,s_*n,n*c) for s_ in(1,-1)]
    rest=trimesh.Trimesh(V,F,process=False); out=[]
    for n,c in cuts:
        hi_,r1=cut(rest,n,c+width/2); mid,lo_=cut(r1,n,c-width/2)
        if name=='Left femur' and n[0]>.5:   # 骨頭のまわりだけ（骨幹は切らない）
            keep=lambda m:np.linalg.norm(m.triangles_center-Pa['hpL'],axis=1)<.034; k=keep(mid); out.append((mid.vertices,mid.faces[k],2)); rest=trimesh.util.concatenate([hi_,lo_,trimesh.Trimesh(mid.vertices,mid.faces[~k],process=False)])
        else: out.append((mid.vertices,mid.faces,2)); rest=trimesh.util.concatenate([hi_,lo_])
    out.append((rest.vertices,rest.faces,0)); V2,F2,c2,n_=[],[],[],0
    for v_,f_,c_ in out: v_=np.asarray(v_); V2.append(v_);F2.append(np.asarray(f_)+n_);c2.append(np.full(len(v_),c_)); n_+=len(v_)
    return np.concatenate(V2),np.concatenate(F2),np.concatenate(c2)
def tendon(V):
    """筋の両端の細い所（腱）ほど1に近い値。長い軸に沿って輪切りの面積を測る"""
    from scipy.spatial import ConvexHull
    c=V.mean(0); ax=np.linalg.svd(V-c,full_matrices=False)[2]; q=(V-c)@ax.T; t=(q[:,0]-q[:,0].min())/np.ptp(q[:,0]); N=24; ar=np.zeros(N)
    for i in range(N):
        k=np.abs(t-(i+.5)/N)<.9/N
        if k.sum()>6:
            try: ar[i]=ConvexHull(q[k][:,1:]).volume
            except Exception: pass
    r=np.convolve(np.r_[ar[0],ar,ar[-1]],[.25,.5,.25],'valid')/ar.max(); b=int(r.argmax()); r[:b]=np.minimum.accumulate(r[:b][::-1])[::-1] if b else r[:b]; r[b:]=np.minimum.accumulate(r[b:])
    x=np.interp(t,(np.arange(N)+.5)/N,r); e=np.minimum(t,1-t); up=(np.corrcoef(t,V[:,1])[0,1]>0)==(t>.5); return (1-np.clip((x-.07)/.20,0,1))*np.clip((np.where(up,.16,.40)-e)/.08,0,1)   # 上の端の腱は短く、下の端の腱は長い
