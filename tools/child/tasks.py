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
}

# 手の演技（時刻, 握り, 指の開き, 前腕のひねりの足し分, 手首の曲げの足し分）。握り 0＝開く .35＝力の抜けた手 1＝軽いこぶし。ひねりは＋で手のひらが後ろ・下へ
_H=dict(
 zenten=[(0,.38,0,0,6),(.25,.45,0,10,12),(.55,.08,8,20,-10),(.8,0,9,0,0),(1.3,.05,6,0,0),(1.5,.42,1,-10,15),(1.72,.62,0,-25,8),(1.95,.30,2,15,-8),(2.15,.16,4,45,-14),(2.4,.40,1,25,14),(2.75,.36,0,4,8),(3.0,.38,0,0,6)],
 koten=[(0,.38,0,0,6),(.25,.46,0,15,12),(.5,.18,3,45,-10),(.78,.62,0,0,10),(1.02,.35,2,0,0),(1.25,.03,9,0,0),(1.9,.0,9,0,0),(2.12,.30,3,15,10),(2.35,.50,0,20,16),(2.7,.36,0,4,8),(3.0,.38,0,0,6)],
 sokuten=[(0,.10,5,0,0),(.3,.14,4,0,8),(.6,.05,9,0,-8),(.85,0,10,0,0),(1.5,0,10,0,0),(1.72,.34,2,10,18),(1.95,.24,3,20,-10),(2.3,.10,5,0,0),(2.8,.12,5,0,2)],
 jump=[(0,.38,0,0,6),(.22,.55,0,10,10),(.48,.92,0,35,-18),(.66,.95,0,10,10),(.82,.60,0,-10,-18),(1.0,.22,4,20,-10),(1.2,.12,7,55,14),(1.36,.20,5,50,-14),(1.58,.48,0,15,14),(1.85,.38,0,2,7),(2.0,.38,0,0,6)])
for _k,_v in _H.items(): TASKS[_k]['hand']=_v
