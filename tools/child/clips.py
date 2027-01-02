"""動きのページ（app/src）が使う軽い動きのデータを作る。元＝models/child9/solved/*.json（力学から解いた動き、60コマ/秒）。
使い方: python3 tools/child/clips.py   → models/child9/clips/<ページ>.js
- マット・跳び箱：30コマ/秒に間引き、lib/childclip.js が前後4コマを通る曲線で補う（関節の位置のずれは、実物の大きさで1cm未満。下の check が毎回確かめる）
- 縄跳び：くり返しの1回分だけを持つ（1回を同じ間隔の N 枚に取り直す）
- 動かない関節（縄跳びの指など）は1つだけ持つ
"""
import base64,json,pathlib
import numpy as np
R=pathlib.Path(__file__).resolve().parents[2]; C=R/'models/child9'
PAGES=dict(vault=dict(kaikyaku='kaikyaku',kakaekomi='kakaekomi',daijou='daijou'),roll=dict(zenten='zenten',koten='koten'),cartwheel=dict(sokuten='sokuten'),
           chestpass=dict(chest='chest'),
           longrope=dict(same='onawa_same',alt='onawa_alt',ma='mawasu_a',mb='mawasu_b'),
           jumprope=dict(mae='nawa',kake='kakeashi',niju='nijuu',sanju='sanjuu'))
LOOP=dict(nawa=(.48,24),kakeashi=(.84,36),nijuu=(.62,36),sanjuu=(.68,42),mawasu_a=(1.2,36),mawasu_b=(1.2,36))   # 1回の秒数, 枚数
b64=lambda a:base64.b64encode(a.tobytes()).decode()
def load(f): s=(C/f).read_text(); return json.JSONDecoder().raw_decode(s[s.index('{'):])[0]
META=load('practical.js')['meta']
def curve(a,x,loop=False):   # lib/childclip.js と同じ補い方
    n=len(a); i=np.floor(x).astype(int); i=i if loop else np.minimum(i,n-2); u=(x-i).reshape((-1,)+(1,)*(a.ndim-1)); g=lambda k:a[k%n if loop else np.clip(k,0,n-1)]
    p0,p1,p2,p3=g(i-1),g(i),g(i+1),g(i+2)
    if a.ndim==3: p0,p2,p3=[p*np.where((p*p1).sum(-1,keepdims=True)<0,-1,1) for p in(p0,p2,p3)]
    r=.5*(2*p1+(p2-p0)*u+(2*p0-5*p1+4*p2-p3)*u*u+(3*p1-p0-3*p2+p3)*u**3); return r/np.linalg.norm(r,axis=-1,keepdims=True) if a.ndim==3 else r
def qm(a,b): u,v,w,s=a[...,:3],b[...,:3],a[...,3:],b[...,3:]; return np.concatenate([w*v+s*u+np.cross(u,v),w*s-(u*v).sum(-1,keepdims=True)],-1)
def rot(q,v): t=2*np.cross(q[...,:3],v); return v+q[...,3:]*t+np.cross(q[...,:3],t)
def fk(names,q,p):
    par={n:(META['names'][k] if k>=0 else None) for n,k in zip(META['names'],META['parent'])}; G={}; P={}
    def go(n):
        if n in P: return
        if par[n]: go(par[n]); g,o=G[par[n]],P[par[n]]
        else: g,o=q[:,-1],p
        P[n]=o+rot(g,np.broadcast_to(np.array(META['joints'][n],float),o.shape)); G[n]=qm(g,q[:,names.index(n)]) if n in names else g
    for n in names: go(n)
    return P
def crew(o,nm,Q,P,d,src):
    """大なわ（大勢）用：指は持たない。体の位置は重心の通り道からのずれにし、足首の位置と足の傾き（かかとの上がり、度）を別に持つ（lib/childcrew.js の crewClips が使う）"""
    n=len(Q); A=fk(nm,Q,P); c=np.array(d['com'])[:,2]; cz=np.interp(np.arange(n)/o['fps'],np.arange(len(c))/d['fps'],c) if src.startswith('onawa') else np.zeros(n)
    cy=np.interp(np.arange(n)/o['fps'],np.arange(len(c))/d['fps'],np.array(d['com'])[:,1])   # 重心の高さ（浮く高さを縮める時に使う）
    nx=[j for j in range(len(nm)) if not(nm[j][0]=='f' and nm[j][1].isdigit())]; P=P.copy(); P[:,2]-=cz; par={a:(META['names'][k] if k>=0 else None) for a,k in zip(META['names'],META['parent'])}
    f=[]
    for s in 'LR':
        ch=[]; k='an'+s
        while k: ch.insert(0,k); k=par[k]
        g=Q[:,-1]
        for k in ch:
            if k in nm: g=qm(g,Q[:,nm.index(k)])
        z=rot(g,np.broadcast_to([0.,0.,1.],(n,3))); a=A['an'+s].copy(); a[:,2]-=cz; f.append(np.c_[a*4096,np.degrees(np.arctan2(-z[:,1],np.hypot(z[:,0],z[:,2])))*100])
    o.update(names=[nm[j] for j in nx],q=b64(np.round(Q[:,nx+[len(nm)]]*32767).astype('<i2')),p=b64(np.round(np.c_[P,cy]*4096).astype('<i2')),foot=b64(np.round(np.concatenate(f,1)).astype('<i2')),still={})
def clip(src):
    d=json.loads((C/'solved'/f'{src}.json').read_text()); n,f,nm=d['n'],d['fps'],d['names']; q=np.array(d['q'],float).reshape(n,-1,4); p=np.array(d['p'],float).reshape(n,3)
    for i in range(1,n): q[i]*=np.where((q[i]*q[i-1]).sum(-1,keepdims=True)<0,-1,1)
    if src in LOOP: per,N=LOOP[src]; x=np.arange(N)*per/N*f; Q,P=curve(q,x),curve(p,x); fps=N/per; dur=per; m=int(per*f); y=np.arange(m)/f*fps; A=fk(nm,q[:m],p[:m]); B=fk(nm,curve(Q,y,True),curve(P,y,True))
    else: N=(n-1+1)//2+1; x=np.minimum(np.arange(N)*2.,n-1); Q,P=q[::2],p[::2]; N=len(Q); fps=f/2; dur=(N-1)/fps; m=(N-1)*2+1; y=np.arange(m)/2; A=fk(nm,q[:m],p[:m]); B=fk(nm,curve(Q,y),curve(P,y))
    err=max(np.linalg.norm(A[k]-B[k],axis=-1).max() for k in A)*100
    still=[j for j in range(len(nm)) if np.abs(Q[:,j]*np.sign((Q[:,j]*Q[0,j]).sum(-1,keepdims=True))-Q[0,j]).max()<2e-3]; mv=[j for j in range(len(nm)) if j not in still]+[len(nm)]
    o=dict(n=N,fps=round(fps,5),dur=round(dur,5),names=[nm[j] for j in mv[:-1]],q=b64(np.round(Q[:,mv]*32767).astype('<i2')),p=b64(np.round(P*4096).astype('<i2')),still={nm[j]:np.round(Q[0,j],4).tolist() for j in still})
    if src in LOOP: o['loop']=1
    if src.startswith(('onawa','mawasu')): crew(o,nm,Q,P,d,src)
    for k in('rope','scene','ball'):
        if d.get(k): o[k]=json.loads(json.dumps(d[k]))
    if o.get('scene',{}).get('bend'): o['scene']['bend']=[round(v,4) for v in o['scene']['bend']]; o['sfps']=f
    if d.get('eye'): o['look']=np.round(np.array(d['eye']).reshape(n,6)[::2,3:],2).ravel().tolist()
    return o,err
if __name__=='__main__':
    (C/'clips').mkdir(exist_ok=True)
    for pg,t in PAGES.items():
        out={}
        for k,src in t.items(): out[k],e=clip(src); print(pg,k,out[k]['n'],'枚 補いのずれ最大 %.2fcm（実寸）'%(e/META['scale'])); assert e<1.25
        f=C/'clips'/f'{pg}.js'; f.write_text('// 生成物：tools/child/clips.py で作る。直接直さない\nwindow.CHILD9_CLIPS='+json.dumps(out,ensure_ascii=False,separators=(',',':'))+';\n'); print(f.name,f.stat().st_size//1024,'KB')
