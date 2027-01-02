"""技ごとの手がかり（だいたいの姿勢の順番と、技として満たすこと）。角度は度、時刻は秒、長さは実物の m。
手がかりは出発点にすぎない。時間・位置・角度の細部は solve.py が力学から決める。"""
import torch
relu=torch.relu
def win(t,a,b,e=.05): return torch.sigmoid((t-a)/e*4)*torch.sigmoid((b-t)/e*4)
def roll_goal(c):
    t,D=c['tm'],c['D']; X,h,fn=c['X'],c['h'],c['fn']; l={}; hand,foot,head=c['hand'],c['foot'],c['head']
    st=c['guess'][0]; Q,S=c['Q'],c['S']; n=len(t); ends=torch.cat([(Q[:5]-c['guess'][:5]),(Q[-8:]-c['guess'][-8:])]); l['始めと終わり']=(ends**2).sum(1).mean()*3+((S[-8:,3]-2*torch.pi)**2).mean()*20+(S[:5,3]**2).mean()*20
    on=win(t,.80,1.22)[:,None]; l['手をつく']=(on*(h[:,hand]-.004)**2).mean()*900                                     # 手のひらを床に
    late=torch.sigmoid((t-1.45)*30)[:,None]; l['手で押さない']=(late*fn[:,hand]).sum(1).mean()*2+(late*relu(.03-h[:,hand])).mean()*20
    up=win(t,0,.55)[:,None]; l['始めは足']=(up*fn[:,~foot]).sum(1).mean()*2
    l['立つ時は足だけ']=(torch.sigmoid((t-2.15)*25)[:,None]*fn[:,~foot]).sum(1).mean()*3
    l['床から離れない']=(relu(.35-fn.sum(1))**2).mean()*8+(torch.sigmoid((t-1.15)*30)*torch.sigmoid((2.05-t)*30)*relu(h.min(1).values-.002)).mean()*60
    bh=c['bh']; l['頭の後ろがふれる']=(win(t,1.24,1.32)*relu(h[:,bh].min(1).values-.006)**2).mean()*3e3; w_=win(t,1.5,1.95); j=c['cols'].index('shF'); l['手はすねの前へ']=(w_*relu(Q[:,j]-95*D)**2).mean()*1.5; k=c['cols'].index('kn'); l['ひざをのばして押す']=(win(t,1.05,1.2)*relu(Q[:,k]-32*D)**2).mean()*1.5
    vz=(c['c'][1:,2]-c['c'][:-1,2])/c['dt']; l['速さ']=(relu(vz-.95)**2).mean()*30
    hd=(fn*head).sum(1); l['頭に体重をのせない']=(relu(hd-.25)**2).mean()*6                                      # 頭の後ろは触れるだけ
    return l
def cart_goal(c):
    """側転（横向きに立ち、左へ回る）。左手→右手→右足→左足の順。ひじ・ひざを伸ばし、腰が手の真上を通る"""
    t,D,Q,S=c['tm'],c['D'],c['Q'],c['S']; h,fn=c['h'],c['fn']; l={}; nm=c['names']; sd=lambda m,s:m&torch.tensor([n.endswith(s) for n in nm]); col=c['cols'].index
    on=dict(hL=[(.80,1.36)],hR=[(1.02,1.60)],fL=[(-1,.92),(1.78,9)],fR=[(-1,.70),(1.55,9)]); M=dict(hL=sd(c['hand'],'L'),hR=sd(c['hand'],'R'),fL=sd(c['foot'],'L'),fR=sd(c['foot'],'R'))
    e=0; z=0; lift=0
    for k,ws in on.items():
        W=sum(win(t,a,b,.03) for a,b in ws)[:,None]; w2=sum(win(t,a-.06,b+.06,.03) for a,b in ws).clamp(0,1)[:,None]
        if k[0]=='h': e=e+(W*(h[:,M[k]]-.005)**2).mean()*1500
        else: e=e+(W[:,0]*relu(h[:,M[k]].min(1).values-.003)**2).mean()*3000
        z=z+((1-w2)*fn[:,M[k]]).sum(1).mean()*6; lift=lift+((1-w2)*relu(.03-h[:,M[k]])).mean()*15
    l['手足をつく']=e; l['つく順番']=z+lift; other=~(c['hand']|c['foot']); l['ほかはつかない']=(fn*other).sum(1).mean()*10+(relu(.05-h[:,other])**2).sum(1).mean()*0+(relu(.07-h[:,c['head']])).mean()*20
    g=c['guess']; l['始めと終わり']=(torch.cat([Q[:5]-g[:5],Q[-8:]-g[-8:]])**2).sum(1).mean()*2+((S[-8:,5]+2*torch.pi)**2).mean()*20+(S[:5,5]**2).mean()*20+(S[:,3:5]**2).mean()*.3+((S[-8:,3:5])**2).mean()*5
    mid=win(t,1.0,1.5); up=win(t,1.12,1.34); l['のびる']=(mid*(Q[:,col('knL')]**2+Q[:,col('knR')]**2)).mean()*2+(win(t,.85,1.6)*(relu(Q[:,col('elL')]-8*D)**2+relu(Q[:,col('elR')]-8*D)**2)).mean()*4+(up*relu(25*D-Q[:,col('hpAL')])**2+up*relu(25*D-Q[:,col('hpAR')])**2).mean()*3+(up*(Q[:,col('hpFL')]**2+Q[:,col('hpFR')]**2)).mean()*.8
    wl,wr=[c['pw'][:,c['B'].ix[n],:] for n in('wrL','wrR')]; both=win(t,1.02,1.36); l['手は肩幅']=(both*relu(.27-(wr[:,0]-wl[:,0]))**2).mean()*60+(both*(wr[:,2]-wl[:,2])**2).mean()*20
    l['腰を高く']=(up*relu(.80-c['pw'][:,0,1])**2).mean()*40; return l
def jump_goal(c):
    """その場でのジャンプ：反動をつけて両足で踏み切り、滞空0.42秒（跳躍高22cm＝8歳の実測の平均）で、ひざを曲げて着地する"""
    t,D,Q,S=c['tm'],c['D'],c['Q'],c['S']; h,fn,f=c['h'],c['fn'],c['foot']; l={}; g=c['guess']; air=win(t,.80,1.22,.015)[:,None]; gr=1-win(t,.78,1.24,.02)
    l['始めと終わり']=(torch.cat([Q[:5]-g[:5],Q[-8:]-g[-8:]])**2).sum(1).mean()*3+(S[:,4:6]**2).mean()*5; l['空中']=(air*fn).sum(1).mean()*5+(air*relu(.01-h)).mean()*20; l['足をつく']=(gr*relu(h[:,f].min(1).values-.003)**2).mean()*3e3+(gr[:,None]*fn[:,~f]).sum(1).mean()*5
    l['その場']=((c['c'][-1,2]-c['c'][0,2])**2)*5; return l
def back_goal(c):
    """後転：しゃがんで腰から背中へ転がり、耳の横に手をついて押し、足の裏で立つ"""
    t,D,Q,S=c['tm'],c['D'],c['Q'],c['S']; h,fn=c['h'],c['fn']; l={}; hand,foot,head=c['hand'],c['foot'],c['head']; g=c['guess']; col=c['cols'].index
    l['始めと終わり']=(torch.cat([Q[:5]-g[:5],Q[-8:]-g[-8:]])**2).sum(1).mean()*3+((S[-8:,3]+2*torch.pi)**2).mean()*20+(S[:5,3]**2).mean()*20
    on=win(t,1.42,1.86)[:,None]; l['手をつく']=(on*(h[:,hand]-.004)**2).mean()*900; l['手で押す']=(win(t,1.5,1.8)*relu(.45-(fn*hand).sum(1))**2).mean()*4
    off=torch.sigmoid((1.25-t)*30)+torch.sigmoid((t-2.05)*30); l['手はほかではつかない']=(off[:,None]*fn[:,hand]).sum(1).mean()*3+(off[:,None]*relu(.03-h[:,hand])).mean()*20
    l['足だけで立つ']=((win(t,-1,.5)+torch.sigmoid((t-2.1)*25))[:,None]*fn[:,~foot]).sum(1).mean()*3
    l['床から離れない']=(relu(.35-fn.sum(1))**2).mean()*8+(win(t,.7,2.1)*relu(h.min(1).values-.002)).mean()*60; hd=(fn*head).sum(1); l['頭に体重をのせない']=(relu(hd-.3)**2).mean()*6
    vz=-(c['c'][1:,2]-c['c'][:-1,2])/c['dt']; l['速さ']=(relu(vz-1.1)**2).mean()*30; return l
ROPE=dict(P=.48,Tc=.285,tb=.382,lead=55)   # 前とび：1回0.48秒（お手本動画）、接地0.285秒・滞空0.195秒（空中重心上昇4.7cm、2.08Hz両足跳躍の物理と実測研究に合わせる）。なわ通過0.382秒、手先が55°先行
def rope_goal(c):
    """前とび（両足・1回旋1跳躍）。かかとを浮かせて低く弾み、脇を軽く閉め、手首の2軸（屈伸＋橈尺屈）で持ち手の先を回す"""
    t,D,Q,S=c['tq'],c['D'],c['Q'],c['S']; h,fn,f=c['h'],c['fn'],c['foot']; l={}; P,Tc=ROPE['P'],ROPE['Tc']; u=t%P; col=c['cols'].index; ix=c['B'].ix; pw=c['pw']; Rw=c['Rw']
    on=((u>.012)&(u<Tc-.012)).float(); air=((u>Tc+.008)&(u<P-.008)).float()[:,None]
    l['空中']=(air*fn).sum(1).mean()*10+(air*relu(.006-h)).sum(1).mean()*3
    l['足をつく']=(on*relu(h[:,f].min(1).values-.002)**2).mean()*5e3+(fn[:,~f]).sum(1).mean()*5
    mid=(torch.sigmoid((u-Tc-.055)*80)*torch.sigmoid((P-.055-u)*80))
    l['なわの分だけ上がる']=(mid*relu(.048-h.min(1).values)**2).mean()*500
    l['跳びすぎない']=(air[:,0]*relu(h.min(1).values-.085)**2).mean()*250
    l['かかとを落とさない']=(on*relu(4*D-Q[:,col('an')])**2).mean()*8
    l['その場']=((c['c'][:,2]-c['c'][:,2].mean())**2).mean()*200+(S[:,0]**2).mean()*50+(S[:,4:6]**2).mean()*5
    th=2*torch.pi*(t-ROPE['tb'])/P+ROPE['lead']*D
    ct,st=torch.cos(th),torch.sin(th)
    for sd,sx in(('L',1),('R',-1)):
        # 手首関節はほぼ固定（小さな揺れ）、持ち手の先端（lib/childprops.js の grip と同じ位置）を円に回す
        tl=torch.tensor([sx*0.08204,-0.09326,0.02705],dtype=pw.dtype)
        w=pw[:,ix['wr'+sd]]-pw[:,0]; e=pw[:,ix['el'+sd]]-pw[:,0]
        tip=pw[:,ix['wr'+sd]]+torch.einsum('tab,b->ta',Rw[:,ix['wr'+sd]],tl)-pw[:,0]
        w_to=torch.stack([w[:,0]*0+sx*.250,w[:,0]*0+.108-.006*ct,w[:,0]*0+.140-.006*st],1)
        t_to=torch.stack([tip[:,0]*0+sx*.295,tip[:,0]*0+.155-.042*ct,tip[:,0]*0+.240-.026*st],1)
        l['手首の位置'+sd]=((w-w_to)**2).sum(1).mean()*400
        l['持ち手の円'+sd]=((tip-t_to)**2).sum(1).mean()*900
        l['ひじは横'+sd]=((e[:,0]-sx*.178)**2+relu(e[:,2]-.015)**2).mean()*120
        inn=Rw[:,ix['fr'+sd],:,2]
        l['前腕の内側'+sd]=(relu(.55-(-sx)*inn[:,0])**2+relu(.02-inn[:,1])**2).mean()*18
    l['頭は正面']=((S[:,3]+Q[:,[col(k) for k in('spine','spine2','chest','neck','head')]].sum(1)-3*D)**2).mean()*6
    return l
def win3(t,ws,e=.02): return sum(win(t,a,b,e) for a,b in ws)
VS=dict(board=(-.77,-.28,.02,.10,.30),box=(0.,.80,.175,.60))    # 踏切板と跳び箱（m、実物）。高さ60cm・長さ80cm・上の幅35cm
VT=dict(fL=[(.04,.18),(.32,.48),(1.11,9)],fR=[(.32,.48),(1.11,9)],hL=[(.63,.81)],hR=[(.63,.81)])
def vault_goal(c):
    """開脚跳び：助走の最後の一歩→短いハードル→両足で踏み切る→跳び箱の奥に両手をついて肩を前へ送り出し突き放す→開脚して越える→上体を起こし着地→両手を上げて止まる"""
    t,D,Q,S=c['tm'],c['D'],c['Q'],c['S']; h,fn,X=c['h'],c['fn'],c['X']; l={}; nm=c['names']; sd=lambda m,s:m&torch.tensor([n.endswith(s) for n in nm]); col=c['cols'].index; ix=c['B'].ix; pw=c['pw']; g=c['guess']
    M=dict(hL=sd(c['hand'],'L'),hR=sd(c['hand'],'R'),fL=sd(c['foot'],'L'),fR=sd(c['foot'],'R')); e=0; z=0; up=0
    for k,ws in VT.items():
        W=win3(t,ws,.015); w2=sum(((t>a-.012)&(t<b+.012)).float() for a,b in ws)
        e=e+((W[:,None]*(h[:,M[k]]-.005)**2).mean()*700 if k[0]=='h' else (W*relu(h[:,M[k]].min(1).values-.003)**2).mean()*3000)
        w3=sum(win(t,a-.05,b+.05,.03) for a,b in ws).clamp(0,1); z=z+((1-w2)[:,None]*fn[:,M[k]]).sum(1).mean()*10; up=up+((1-w3)[:,None]*relu(.03-h[:,M[k]])).mean()*15
    l['手足をつく']=e; l['つく順番']=z+up; o=~(c['hand']|c['foot']); l['ほかはつかない']=(fn*o).sum(1).mean()*10+(relu(.02-h[:,o])).mean()*40
    H=VS['box'][3]; near=((X[:,:,2]>-.04)&(X[:,:,2]<.10)&(t[:,None]<.65)).float()*c['hand']; l['手は箱の上を通る']=(near*relu(H+.03-X[:,:,1])).sum(1).mean()*4
    hw=win(t,.64,.80,.02); shw=win(t,.70,.80,.02); by=win(t,.34,.46,.02); ld=torch.sigmoid((t-1.14)*60); st=win(t,.05,.17,.02)
    for s_,sx in(('L',1),('R',-1)):
        w=pw[:,ix['wr'+s_]]; sh=pw[:,ix['sh'+s_]]; a=pw[:,ix['an'+s_]]
        l['手の場所'+s_]=(hw*((w[:,0]-sx*.11)**2+(w[:,2]-.59)**2)).mean()*70
        l['肩を前へ'+s_]=(shw*relu((w[:,2]+.03)-sh[:,2])**2).mean()*90
        l['足の場所'+s_]=(by*((a[:,0]-sx*.05)**2+(a[:,2]+.56)**2)).mean()*60+(ld*((a[:,0]-sx*.085)**2+(a[:,2]-1.40)**2)).mean()*45
    l['最後の一歩']=(st*(pw[:,ix['anL'],2]+1.48)**2).mean()*40
    n=14; l['止まる']=((Q[-n:]-g[-n:])**2).sum(1).mean()*4+(S[-n:,3]**2).mean()*20+((c['c'][-n:]-c['c'][-1])**2).sum(1).mean()*200
    l['まっすぐ']=(S[:,0]**2).mean()*4+(S[:,4:6]**2).sum(1).mean()*1.
    v=(c['c'][1:]-c['c'][:-1])/c['dt']; l['助走の速さ']=((v[:5,2]-2.9)**2).mean()*2
    op=win(t,.66,.95,.03); l['脚を開く']=(op*(relu(40*D-Q[:,col('hpAL')])**2+relu(40*D-Q[:,col('hpAR')])**2)).mean()*8+(op*(relu(Q[:,col('knL')]-14*D)**2+relu(Q[:,col('knR')]-14*D)**2)).mean()*5+(op*(relu(26*D-Q[:,col('anL')])**2+relu(26*D-Q[:,col('anR')])**2)).mean()*4
    l['腰を高く']=(win(t,.66,.90,.02)*relu(.86-pw[:,0,1])**2).mean()*35
    l['腕で支える']=(hw*(relu(Q[:,col('elL')]-18*D)**2+relu(Q[:,col('elR')]-18*D)**2)).mean()*5+(win(t,.66,.78,.02)*relu(.35-(fn*c['hand']).sum(1))**2).mean()*4
    # 着地はひざを適度に曲げて止め、深く潰れすぎない
    lnd=win(t,1.11,1.45,.03); l['着地でつぶれない']=(lnd*relu(.49-pw[:,0,1])**2).mean()*40+(lnd*(relu(Q[:,col('knL')]-72*D)**2+relu(Q[:,col('knR')]-72*D)**2)).mean()*4
    # 着地後に上体を起こして立つ
    fin=win(t,1.85,2.45,.05); l['決めポーズ腕']=(fin*((Q[:,col('shFL')]-138*D)**2+(Q[:,col('shFR')]-138*D)**2+(Q[:,col('shAL')]-20*D)**2+(Q[:,col('shAR')]-20*D)**2)).mean()*4
    return l
STAND=dict(spine=0,spine2=0,chest=0,neck=0,head=0,shF=3,shA=8,shR=0,el=8,fr=80,wr=0,hpF=0,hpA=2,hpR=-5,kn=2,an=0,to=0)
TASKS={
 'zenten':dict(name='前転',dur=3.0,cols=['spine','spine2','chest','neck','head','shF','shA','shR','el','fr','wr','hpF','hpA','hpR','kn','an','to'],goal=roll_goal,
  gw=dict(fr=.6,wr=.5,to=.4,an=.5,shR=1.,shA=1.2),
  pose=[(0,STAND),(.15,{}),(.62,dict(hpF=112,kn=125,an=-25,to=25,spine=20,spine2=12,chest=6,neck=5,shF=75,shA=6,shR=35,el=20,fr=120,wr=-20)),
   (.88,dict(hpF=100,kn=88,an=-12,to=35,spine=25,spine2=18,chest=10,neck=30,head=15,shF=110,el=35,wr=-65)),(1.12,dict(hpF=92,kn=45,an=15,to=40,spine=30,spine2=23,chest=11,neck=44,head=20,shF=125,el=85,wr=-70)),
   (1.35,dict(hpF=105,kn=70,an=30,to=0,neck=46,shF=130,el=100,wr=-30)),(1.6,dict(hpF=122,kn=115,an=20,neck=44,shF=90,el=60,wr=0,fr=90,shR=10)),(1.85,dict(hpF=128,kn=138,an=-5,neck=35,shF=75,el=30)),
   (2.1,dict(hpF=124,kn=132,an=-25,spine=26,spine2=18,chest=8,neck=15,head=8,shF=85,el=15)),(2.4,dict(hpF=75,kn=85,an=-22,spine=12,spine2=8,chest=3,neck=0,head=0,shF=60)),(2.75,STAND),(3.0,STAND)],
  pos=[(0,[0,.669,0]),(.15,[0,.669,0]),(.62,[0,.27,-.10]),(.88,[0,.42,.03]),(1.12,[0,.47,.24]),(1.35,[0,.34,.52]),(1.6,[0,.13,.74]),(1.85,[0,.11,.92]),(2.1,[0,.22,1.12]),(2.4,[0,.36,1.19]),(2.75,[0,.669,1.25]),(3.0,[0,.669,1.25])],
  ori=[(0,[0,0,0]),(.15,[0,0,0]),(.62,[25,0,0]),(.88,[60,0,0]),(1.12,[110,0,0]),(1.35,[175,0,0]),(1.6,[240,0,0]),(1.85,[305,0,0]),(2.1,[365,0,0]),(2.4,[385,0,0]),(2.75,[360,0,0]),(3.0,[360,0,0])]),
 'sokuten':dict(name='側転',dur=2.8,fps=40,goal=cart_goal,smooth=1.,wrlo=-88,
  cols=['spine','spine2','chest','neck','head','spineZ','spine2Z','chestZ','neckZ','headZ','spineY','spine2Y','chestY','neckY']+[a+s for s in 'LR' for a in('shF','shA','shR','el','fr','wr','hpF','hpA','hpR','kn','an','to')],gw=dict(fr=.5,wr=.5,to=.3,an=.4,shR=.7),
  pose=[(0,dict(shAL=150,shAR=150,elL=5,elR=5,frL=90,frR=90,hpAL=18,hpAR=18,hpRL=-25,hpRR=-25,knL=2,knR=2)),(.2,{}),
   (.55,dict(spineZ=-6,spine2Z=-6,hpFL=45,knL=45,anL=-18,hpAL=25,hpAR=30,shAL=155,shAR=155,shRL=10,shRR=10)),(.82,dict(spineZ=-10,spine2Z=-8,chestZ=-5,hpFL=55,knL=35,anL=-10,hpAL=44,hpAR=42,shAL=160,shAR=150,wrL=-60,wrR=-50,neckZ=10,knR=0,toR=30,anR=20)),
   (1.05,dict(hpFL=25,knL=12,anL=35,anR=40,toR=0,hpAL=42,hpAR=44,shAL=158,shAR=158,wrL=-80,wrR=-80,spineZ=0,spine2Z=0,chestZ=0,neckZ=0)),(1.25,dict(hpFL=5,knL=3,hpAL=40,hpAR=40,shAL=160,shAR=160)),
   (1.5,dict(hpFR=25,knR=12,hpAR=42,hpAL=44,anR=0,shAL=165,shAR=168,wrL=-45,spineZ=6,spine2Z=5)),(1.68,dict(hpFR=50,knR=38,anR=-12,hpAR=35,hpAL=42,shAL=160,shAR=160,wrR=-40)),(1.9,dict(hpFR=35,knR=35,anR=-12,hpAL=25,hpAR=25,anL=0,wrL=-10,wrR=-10,spineZ=3,spine2Z=3)),
   (2.3,dict(hpFR=0,hpFL=0,knR=2,knL=2,anR=0,anL=0,hpAL=18,hpAR=18,hpRL=-25,hpRR=-25,shAL=150,shAR=150,shRL=0,shRR=0,wrL=0,wrR=0,spineZ=0,spine2Z=0)),(2.8,{})],
  pos=[(0,[0,.64,0]),(.2,[0,.64,0]),(.55,[.10,.53,-.06]),(.82,[.30,.60,-.06]),(1.05,[.52,.78,0]),(1.25,[.70,.84,0]),(1.5,[.95,.74,0]),(1.68,[1.12,.60,-.04]),(1.9,[1.25,.58,-.04]),(2.3,[1.38,.64,0]),(2.8,[1.38,.64,0])],
  ori=[(0,[0,0,0]),(.2,[0,0,0]),(.55,[10,0,-30]),(.82,[10,0,-90]),(1.05,[0,0,-145]),(1.25,[0,0,-185]),(1.5,[0,0,-240]),(1.68,[10,0,-285]),(1.9,[10,0,-325]),(2.3,[0,0,-360]),(2.8,[0,0,-360])]),
 'jump':dict(name='その場ジャンプ',even=0,tq=.25,dur=2.0,fps=50,knot=.07,goal=jump_goal,cols=['spine','spine2','chest','neck','head','shF','shA','shR','el','fr','wr','hpF','hpA','hpR','kn','an','to'],
  pose=[(0,STAND),(.1,{}),(.5,dict(hpF=75,kn=80,an=-25,spine=10,spine2=5,shF=-45,el=15,neck=-5)),(.78,dict(hpF=0,kn=3,an=45,to=35,spine=0,spine2=0,shF=150,el=20,neck=0)),(1.0,dict(hpF=10,kn=10,an=40,to=0,shF=140)),(1.22,dict(hpF=18,kn=18,an=20,shF=90)),(1.47,dict(hpF=70,kn=78,an=-24,spine=8,shF=40)),(1.85,STAND),(2.0,STAND)],
  pos=[(0,[0,.669,0]),(.1,[0,.669,0]),(.5,[0,.50,-.08]),(.78,[0,.75,0]),(1.01,[0,.95,0]),(1.22,[0,.73,0]),(1.47,[0,.47,-.08]),(1.85,[0,.669,0]),(2.0,[0,.669,0])],
  ori=[(0,[0,0,0]),(.1,[0,0,0]),(.5,[28,0,0]),(.78,[0,0,0]),(1.2,[5,0,0]),(1.45,[25,0,0]),(1.85,[0,0,0]),(2.0,[0,0,0])]),
 'koten':dict(name='後転',dur=3.0,goal=back_goal,cols=['spine','spine2','chest','neck','head','shF','shA','shR','el','fr','wr','hpF','hpA','hpR','kn','an','to'],gw=dict(fr=.6,wr=.5,to=.4,an=.5),
  pose=[(0,STAND),(.15,{}),(.6,dict(hpF=115,kn=128,an=-25,spine=22,spine2=14,chest=6,neck=15,head=8,shF=80,shR=20,el=40,fr=110)),(.9,dict(hpF=125,kn=125,an=-5,spine=28,spine2=20,chest=10,neck=40,head=18,shF=120,el=100,wr=-30)),
   (1.15,dict(hpF=125,kn=95,an=20,spine=31,spine2=23,neck=46,head=20,shF=150,el=130,fr=120,wr=-65)),(1.45,dict(hpF=125,kn=90,an=10,shF=155,el=125,wr=-72)),(1.75,dict(hpF=112,kn=80,an=-5,to=30,shF=140,el=75,wr=-70)),
   (2.0,dict(hpF=110,kn=95,an=-20,to=30,spine=25,spine2=18,neck=25,shF=100,el=25,wr=-45)),(2.3,dict(hpF=95,kn=105,an=-27,to=0,spine=15,spine2=8,chest=4,neck=5,head=0,shF=60,wr=-10)),(2.75,STAND),(3.0,STAND)],
  pos=[(0,[0,.669,0]),(.15,[0,.669,0]),(.6,[0,.24,-.13]),(.9,[0,.11,-.30]),(1.15,[0,.14,-.50]),(1.45,[0,.34,-.72]),(1.75,[0,.46,-1.0]),(2.0,[0,.42,-1.2]),(2.3,[0,.36,-1.30]),(2.75,[0,.669,-1.2]),(3.0,[0,.669,-1.2])],
  ori=[(0,[0,0,0]),(.15,[0,0,0]),(.6,[15,0,0]),(.9,[-50,0,0]),(1.15,[-115,0,0]),(1.45,[-185,0,0]),(1.75,[-245,0,0]),(2.0,[-298,0,0]),(2.3,[-328,0,0]),(2.75,[-360,0,0]),(3.0,[-360,0,0])]),
 'nawa':dict(name='縄跳び（前とび）',dur=ROPE['P'],rope=dict(P=ROPE['P'],tb=ROPE['tb'],R=.895,out=.04),cyc=1,even=0,rep=6,fps=100,knot=.04,asm=.012,tq=.08,smooth=.5,goal=rope_goal,
  cols=['spine','spine2','chest','neck','head','shF','shA','shR','el','fr','wr','wrZ','hpF','hpA','hpR','kn','an','to'],
  gw=dict(shF=.3,shA=.3,shR=.3,el=.3,fr=.8,wr=.2,wrZ=.2,to=.5),
  pose=[(0,dict(hpF=8,hpA=0,hpR=-3,kn=14,an=24,to=24,spine=2,neck=0,shF=-8,shA=16,shR=-26,el=84,fr=65,wr=-10,wrZ=6)),
   (.14,dict(hpF=16,kn=26,an=10,to=18,wr=-4,wrZ=20)),
   (.285,dict(hpF=4,kn=6,an=34,to=28,wr=-18,wrZ=8)),
   (.382,dict(hpF=6,kn=8,an=36,to=0,wr=-22,wrZ=-6)),
   (.48,dict(hpF=8,hpA=0,hpR=-3,kn=14,an=24,to=24,wr=-10,wrZ=6))],
  pos=[(0,[0,.695,0]),(.14,[0,.665,0]),(.285,[0,.715,0]),(.382,[0,.758,0]),(.48,[0,.695,0])],ori=[(0,[4,0,0]),(.48,[4,0,0])]),
 'kaikyaku':dict(name='開脚跳び',dur=2.45,free=1,even=0,fps=80,knot=.045,asm=.015,tq=.03,smooth=.4,smb=.25,wrlo=-88,scene=VS,goal=vault_goal,
  cols=['spine','spine2','chest','neck','head','spineZ','spine2Z','spineY','spine2Y','chestY']+[a+s for s in 'LR' for a in('shF','shA','shR','el','fr','wr','hpF','hpA','hpR','kn','an','to')],gw=dict(fr=.5,wr=.5,to=.3,an=.4,shR=.7),
  pose=[(0,dict(spine=3,hpFL=40,knL=34,anL=-4,hpFR=-10,knR=58,anR=22,hpAL=0,hpAR=0,shFL=-28,shFR=32,shAL=8,shAR=8,elL=78,elR=78,frL=85,frR=85)),
   (.08,dict(hpFL=30,knL=18,anL=-3,hpFR=8,knR=80)),
   (.18,dict(hpFL=-6,knL=14,anL=22,toL=22,hpFR=54,knR=72,shFL=28,shFR=-22)),
   (.26,dict(hpFL=18,knL=45,anL=14,toL=0,hpFR=44,knR=48,anR=6,shFL=-32,shFR=-32,elL=30,elR=30)),
   (.34,dict(hpFL=34,knL=24,anL=0,hpFR=34,knR=24,anR=0,shFL=-18,shFR=-18)),
   (.41,dict(hpFL=38,knL=36,anL=-8,hpFR=38,knR=36,anR=-8,shFL=32,shFR=32)),
   (.48,dict(hpFL=2,knL=6,anL=36,toL=24,hpFR=2,knR=6,anR=36,toR=24,shFL=88,shFR=88,elL=12,elR=12,frL=148,frR=148)),
   (.63,dict(hpFL=38,hpAL=16,knL=10,toL=0,hpFR=38,hpAR=16,knR=10,toR=0,shFL=98,shFR=98,elL=8,elR=8,frL=160,frR=160,wrL=-60,wrR=-60,spine=10,spine2=6,neck=-18)),
   (.73,dict(hpFL=74,hpAL=44,knL=6,anL=36,hpFR=74,hpAR=44,knR=6,anR=36,hpRL=-20,hpRR=-20,shFL=64,shFR=64,wrL=-80,wrR=-80)),
   (.82,dict(hpFL=80,hpAL=44,knL=6,anL=36,hpFR=80,hpAR=44,knR=6,anR=36,shFL=40,shFR=40,wrL=-55,wrR=-55,spine=6,spine2=4)),
   (.96,dict(hpFL=52,hpAL=28,knL=8,anL=26,hpFR=52,hpAR=28,knR=8,anR=26,hpRL=-6,hpRR=-6,shFL=58,shFR=58,wrL=0,wrR=0,frL=100,frR=100,spine=4,spine2=2,neck=-4)),
   (1.11,dict(hpFL=32,hpAL=4,knL=20,anL=6,hpFR=32,hpAR=4,knR=20,anR=6,shFL=68,shFR=68,spine=6,spine2=3)),
   (1.26,dict(hpFL=62,knL=62,anL=-14,hpFR=62,knR=62,anR=-14,shFL=72,shFR=72,spine=8,spine2=4)),
   (1.55,dict(hpFL=28,knL=28,anL=-8,hpFR=28,knR=28,anR=-8,shFL=105,shFR=105,shAL=16,shAR=16,elL=12,elR=12,spine=3,spine2=1,neck=0)),
   (1.88,dict(hpFL=0,knL=2,anL=0,hpFR=0,knR=2,anR=0,hpAL=2,hpAR=2,shFL=138,shFR=138,shAL=20,shAR=20,frL=80,frR=80,elL=8,elR=8,spine=0,spine2=0)),
   (2.45,{})],
  pos=[(0,[0,.67,-1.64]),(.12,[0,.64,-1.28]),(.25,[0,.70,-.89]),(.38,[0,.67,-.54]),(.48,[0,.73,-.25]),(.63,[0,.86,.16]),(.73,[0,.90,.43]),(.82,[0,.91,.65]),(.96,[0,.86,.98]),(1.11,[0,.64,1.34]),(1.26,[0,.52,1.42]),(1.55,[0,.61,1.44]),(1.88,[0,.669,1.45]),(2.45,[0,.669,1.45])],
  ori=[(0,[8,0,0]),(.18,[8,0,0]),(.32,[4,0,0]),(.48,[18,0,0]),(.63,[58,0,0]),(.73,[56,0,0]),(.82,[42,0,0]),(.96,[22,0,0]),(1.11,[14,0,0]),(1.26,[18,0,0]),(1.55,[6,0,0]),(1.88,[0,0,0]),(2.45,[0,0,0])]),
}

# 手の演技（時刻, 握り, 指の開き, 前腕のひねりの足し分, 手首の曲げの足し分）。握り 0＝開く .35＝力の抜けた手 1＝軽いこぶし。ひねりは＋で手のひらが後ろ・下へ
_H=dict(
 zenten=[(0,.38,0,0,6),(.25,.45,0,10,12),(.55,.08,8,20,-10),(.8,0,9,0,0),(1.3,.05,6,0,0),(1.5,.42,1,-10,15),(1.72,.62,0,-25,8),(1.95,.30,2,15,-8),(2.15,.16,4,45,-14),(2.4,.40,1,25,14),(2.75,.36,0,4,8),(3.0,.38,0,0,6)],
 koten=[(0,.38,0,0,6),(.25,.46,0,15,12),(.5,.18,3,45,-10),(.78,.62,0,0,10),(1.02,.35,2,0,0),(1.25,.03,9,0,0),(1.9,.0,9,0,0),(2.12,.30,3,15,10),(2.35,.50,0,20,16),(2.7,.36,0,4,8),(3.0,.38,0,0,6)],
 sokuten=[(0,.10,5,0,0),(.3,.14,4,0,8),(.6,.05,9,0,-8),(.85,0,10,0,0),(1.5,0,10,0,0),(1.72,.34,2,10,18),(1.95,.24,3,20,-10),(2.3,.10,5,0,0),(2.8,.12,5,0,2)],
 nawa=[(0,.97,0,0,0),(10,.97,0,0,0)],
 kaikyaku=[(0,.6,0,0,0),(.26,.55,0,0,0),(.44,.25,3,0,-4),(.60,.02,8,0,0),(0.84,.04,7,0,0),(1.02,.22,3,0,4),(1.22,.14,4,15,-6),(1.6,.08,4,0,0),(1.82,.06,3,0,0),(2.45,.06,3,0,0)],
 jump=[(0,.38,0,0,6),(.22,.55,0,10,10),(.48,.92,0,35,-18),(.66,.95,0,10,10),(.82,.60,0,-10,-18),(1.0,.22,4,20,-10),(1.2,.12,7,55,14),(1.36,.20,5,50,-14),(1.58,.48,0,15,14),(1.85,.38,0,2,7),(2.0,.38,0,0,6)])
for _k,_v in _H.items(): TASKS[_k]['hand']=_v
