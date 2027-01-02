"""技ごとの手がかり（だいたいの姿勢の順番と、技として満たすこと）。角度は度、時刻は秒、長さは実物の m。
手がかりは出発点にすぎない。時間・位置・角度の細部は solve.py が力学から決める。"""
import numpy as np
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
RP=dict(nawa=ROPE,  # st＝足のつく区間（一巡りの中の始まり, 終わり, 足）。turn＝なわ1回の時間
 kakeashi=dict(P=.84,turn=.42,tb=.315,lead=55,st=[(0,.22,'L'),(.42,.64,'R')]),     # 駆け足跳び：1歩0.42秒・接地0.22秒（docs/child-vault-jumprope-plan.md）
 nijuu=dict(P=.62,turn=.31,tb=.265,lead=55,edge=3e4,st=[(0,.22,'LR')]),                      # 二重跳び：滞空0.40秒（高さ約20cm）。計画の接地0.18秒・約24cmは、8歳の垂直跳びの平均（男23cm・女21cm）を毎回こえるので、低くした
 sanjuu=dict(P=.68,turn=.68/3,tb=.440,lead=55,edge=3e4,ps=[.264,.442,.620],warp=[1.35,.44,.68],up=9e3,fmax=4.3,near=.058,st=[(0,.22,'LR')]))   # 三重跳び：滞空0.46秒（高さ約26cm）。なわは空中で平均0.19秒に1周し、足の下を3回通る。8歳の平均の垂直跳びをこえる、よくできる子の動き（仮定）
def step_goal(c):
    """駆け足跳び・二重跳び。手の回し方は rope_goal と同じ"""
    r_=c['task']['rp']; t,D,Q,S=c['tq'],c['D'],c['Q'],c['S']; h,fn,f=c['h'],c['fn'],c['foot']; l={}; P=r_['P']; u=t%P; col=c['cols'].index; ix=c['B'].ix; pw=c['pw']; nm=c['names']; sd=lambda s:f&torch.tensor([n.endswith(s) for n in nm]); e=0; z=0; an=0; A=torch.zeros_like(u)
    two=any(len(k)==1 for _,_,k in r_['st'])
    for s_ in 'LR':
        on=sum(((u>a+.012)&(u<b-.012)).float() for a,b,k in r_['st'] if s_ in k); w2=sum(((u>a-.008)&(u<b+.008)).float() for a,b,k in r_['st'] if s_ in k); A=torch.maximum(A,w2); F=sd(s_)
        e=e+(on*relu(h[:,F].min(1).values-.002)**2).mean()*5e3; z=z+((1-w2)[:,None]*fn[:,F]).sum(1).mean()*10+((1-w2)[:,None]*relu(.006-h[:,F])).sum(1).mean()*3
        ed=sum((((u-a+P/2)%P-P/2>-.02)&((u-a+P/2)%P-P/2<0)|(u>=b)&(u<b+.018)).float() for a,b,k in r_['st'] if s_ in k); e=e+(ed*relu(h[:,F].min(1).values-.008)**2).mean()*r_.get('edge',3e3)   # つく直前・離れた直後は床のすぐ上
        an=an+(on*relu(4*D-Q[:,col('an'+s_ if two else 'an')])**2).mean()*8
        if two:   # 上げている足は前へ引き上げる（足首の高さ約11cm）
            lo=sum(torch.sigmoid((u-a-.05)*70)*torch.sigmoid((b-.03-u)*70) for a,b,k in r_['st'] if s_ not in k); l['足を上げる'+s_]=(lo*(relu(.07-h[:,F].min(1).values)**2*300+relu(35*D-Q[:,col('hpF'+s_)])**2*3)).mean()
    l['脚は交差しない']=apart(c)
    l['足をつく']=e+(fn[:,~f]).sum(1).mean()*5; l['空中']=z; l['かかとを落とさない']=an; air=1-A
    w=(u-r_['tb'])%r_['turn']; ps=(torch.maximum(torch.sigmoid((.022-w)*150),torch.sigmoid((w-r_['turn']+.022)*150)) if 'ps' not in r_ else sum(win(t,x-.018,x+.018,.012) for x in r_['ps']))*air; l['なわの分だけ上がる']=(ps*relu(.05-h.min(1).values)**2).mean()*r_.get('up',1500)
    sup=sum(((u>a)&(u<b)).float()*({'L':1.,'R':-1.}.get(k,0.)) for a,b,k in r_['st']); l['その場']=((c['c'][:,2]-c['c'][:,2].mean())**2).mean()*200+((S[:,0]-.012*sup)**2).mean()*50+(S[:,4:6]**2).mean()*5
    l['頭は正面']=((S[:,3]+Q[:,[col(k) for k in('spine','spine2','chest','neck','head')]].sum(1)-3*D)**2).mean()*6
    if 'near' in r_: l['足をそろえる']=sum((relu(pw[:,ix[j+s_],0].abs()-r_['near'])**2).mean() for j in('an','to') for s_ in 'LR')*900   # 開いていると、なわの脇が足の外側に当たる
    if 'fmax' in r_: l['床の力の上限']=(relu(fn.sum(1)-r_['fmax'])**2).mean()*3
    swing(c,l,r_['tb'],r_['turn'],r_['lead'],two,r_.get('warp')); return l
def swing(c,l,tb,turn,lead,two,warp=None):
    D,Q,pw,Rw=c['D'],c['Q'],c['pw'],c['Rw']; ix=c['B'].ix; th=2*torch.pi*(c['tq']-tb)/turn+lead*D+(warp[0]*torch.sin(2*torch.pi*(c['tq']-warp[1])/warp[2]) if warp else 0); ct,st=torch.cos(th),torch.sin(th)
    for sd,sx in(('L',1),('R',-1)):
        tl=torch.tensor([sx*0.08204,-0.09326,0.02705],dtype=pw.dtype); w=pw[:,ix['wr'+sd]]-pw[:,0]; e=pw[:,ix['el'+sd]]-pw[:,0]; tip=w+torch.einsum('tab,b->ta',Rw[:,ix['wr'+sd]],tl)
        l['手首の位置'+sd]=((w-torch.stack([w[:,0]*0+sx*.25,.108-.006*ct,.140-.006*st],1))**2).sum(1).mean()*400; l['持ち手の円'+sd]=((tip-torch.stack([w[:,0]*0+sx*.295,.155-.042*ct,.240-.026*st],1))**2).sum(1).mean()*900
        l['ひじは横'+sd]=((e[:,0]-sx*.178)**2+relu(e[:,2]-.015)**2).mean()*120; inn=Rw[:,ix['fr'+sd],:,2]; l['前腕の内側'+sd]=(relu(.55-(-sx)*inn[:,0])**2+relu(.02-inn[:,1])**2).mean()*18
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
    l['脚は交差しない']=apart(c)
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
def apart(c,w=None):
    """左右の足首・ひざが重ならない（中心どうし9cm以上。8歳の足の幅は約8cm）"""
    pw=c['pw']; ix=c['B'].ix; w=1. if w is None else w; return sum((w*relu(.045-sx*(pw[:,ix[j+s],0]-(pw[:,ix[j+'L'],0]+pw[:,ix[j+'R'],0])/2))**2).mean()*600 for s,sx in(('L',1),('R',-1)) for j in('kn','an'))
def win3(t,ws,e=.02): return sum(win(t,a,b,e) for a,b in ws)
KB=45000.   # ロイター板のばねの強さ（N/m）。踏切板の弾性の実測 42,200〜55,200 N/m（doi:10.3390/pr13082573 の中の引用）の低い側。小学校向けの板の値は見つからず仮定
def board(b): return dict(board=(b-1.0,b,.03,.155,.25),spring=KB)   # 小学校向けのロイター板：長さ100×幅50×高さ15.5cm（エバニュー EKF405 の表示）。b＝高い側の端の z
VS=dict(**board(-.28),box=(0.,.80,.175,.60))    # 跳び箱：高さ60cm・長さ80cm・上の幅35cm（m、実物）
VT=dict(fL=[(.02,.14),(.32,.455),(1.10,9)],fR=[(.32,.455),(1.10,9)],hL=[(.63,.81)],hR=[(.63,.81)])
def takeoff(c,l,t0,t1,ahead=.20,vy=1.5,vz=2.5):
    """ロイター板で跳ねる踏み切り。足を体の前へ運んで着き（前への勢いを上へ変える）、ひざの曲げを抑え、前足部で踏みつけ、上体を起こしたまま伸びて離れる。
    手本：文部科学省「器械運動指導の手引」p.151〜153 の図、小学生の開脚跳びの動作項目（jjpehss 20057）、踏切板の力の実測（Greenwood & Newton 1996）"""
    t,D,Q,S,pw,fn,X=c['tm'],c['D'],c['Q'],c['S'],c['pw'],c['fn'],c['X']; ix=c['B'].ix; col=c['cols'].index; B=c['B']; C=c['c']; dt=c['dt']
    az=(pw[:,ix['anL'],2]+pw[:,ix['anR'],2])/2; on=win(t,t0,t1,.012); a=win(t,t0-.012,t0+.012,.008); z=win(t,t1-.012,t1+.012,.008)
    v=(C[2:]-C[:-2])/2/dt; v=torch.cat([v[:1],v,v[-1:]])
    l['足を前に運ぶ']=(a*relu(ahead-(az-C[:,2]))**2).mean()*2500
    l['上へ跳ねる']=(win(t,t1+.005,t1+.035,.008)*(relu(vy-v[:,1])**2+.5*relu(v[:,2]-vz)**2)).mean()*70
    tr=S[:,3]+sum(Q[:,col(k)] for k in('spine','spine2','chest')); l['上体を起こす']=(win(t,.03,t1,.012)*(relu(tr-13*D)**2+relu(-4*D-tr)**2)).mean()*60
    k=0
    for s_ in 'LR': kn,hp=Q[:,col('kn'+s_)],Q[:,col('hpF'+s_)]; k=k+(on*relu(kn-38*D)**2).mean()*20+(a*(relu(kn-28*D)**2+relu(15*D-kn)**2)).mean()*12+(z*(relu(kn-9*D)**2+relu(hp-8*D)**2)).mean()*25+(z*(Q[:,col('shF'+s_)]-85*D)**2).mean()*4+(win(t,t0-.17,t0-.09,.02)*relu(Q[:,col('shF'+s_)]+15*D)**2).mean()*3
    fl=win(t,.19,t0-.035,.012); g=0   # 予備踏み切り→踏切板：低く短く。ひざをゆるめたまま両足を前の下へ運ぶ（棒のように蹴り出さない・腰を高く浮かせない・腰で折れない）
    for s_ in 'LR': g=g+(fl*(relu(34*D-Q[:,col('kn'+s_)])**2+relu(Q[:,col('hpF'+s_)]-48*D)**2)).mean()*30+(win(t,.10,t0,.012)*relu(pw[:,ix['an'+s_],1]-.29)**2).mean()*400
    l['空中で腰を折らない']=(win(t,.10,t0,.012)*(relu(tr-7*D)**2+relu(-3*D-tr)**2)).mean()*220+(win(t,.10,t0+.02,.012)*relu(Q[:,[col(k) for k in('spine','spine2','chest')]].sum(1)-10*D)**2).mean()*60
    l['入りは低く']=g+(win(t,.15,t0,.012)*relu(pw[:,0,1]-.752)**2).mean()*6000
    sy=win(t,t0-.01,1.25,.02); l['両脚をそろえる']=sum((sy*(Q[:,col(j+'L')]-Q[:,col(j+'R')])**2).mean()*w for j,w in(('hpF',8),('kn',5),('hpA',3),('an',1)))
    l['ひざと腕']=k; heel=torch.tensor([float(n[:2]=='an' and B.V[i,2]<B.restp[B.ix[n],2]+.01) for n,i in zip(c['names'],B.pt)]); l['前足部で踏む']=(on*(fn*heel).sum(1)**2).mean()*4
def look(c,l):
    """顔の向き：見る点（task['look']）から12°以内に顔を向け（残りは目が動く）、頭を揺らさない。へそを見る間（台上前転）は問わない"""
    import solve; t=c['tm']; e,a,f=solve.gaze(c['task'],c['pw'],c['Rw'],c['B'].ix,t.numpy()); d=a-e; d=d/d.norm(dim=-1,keepdim=True); x=(d*f).sum(-1).clamp(-.999,.999); R=c['Rw'][:,c['B'].ix['head']]
    nv=torch.tensor(np.interp(t.numpy(),[k[0] for k in c['task']['look']],[k[3] for k in c['task']['look']]),dtype=torch.float32)
    l['頭を左右に傾けない']=(R[:,1,0]**2+R[:,0,2]**2).mean()*30; ix=c['B'].ix; pw=c['pw']
    l['両手の間']=(win(t,.30,2.0,.03)*sum(relu(m-(pw[:,ix[k+'L'],0]-pw[:,ix[k+'R'],0]))**2 for k,m in(('wr',.20),('f2b',.17)))).mean()*400   # 肩幅くらいに開けておく（重ねない）
    l['お面が胸に入らない']=(relu(c['Q'][:,c['cols'].index('neck')]+c['Q'][:,c['cols'].index('head')]-48*c['D'])**2).mean()*60
    l['目線']=((1-nv)*relu(torch.acos(x)-12*c['D'])**2).mean()*25; l['頭を揺らさない']=(((R[1:]-R[:-1])/c['dt'])**2).sum((1,2)).mean()*.02+(((R[2:]-2*R[1:-1]+R[:-2])/c['dt']**2)**2).sum((1,2)).mean()*2e-6
def run_up(c,l):
    """助走（左・右→左で踏み込む、の3歩）と、始めの立ち姿"""
    t,D,Q,S,pw=c['tm'],c['D'],c['Q'],c['S'],c['pw']; ix=c['B'].ix; col=c['cols'].index; h=c['h']; nm=c['names']; C=c['c']; dt=c['dt']; e=0; g=c['guess']
    for s,a,b,z in c['task']['steps']:
        w=win(t,a+.03,b-.05,.015); p=pw[:,ix['an'+s]]; e=e+(w*((p[:,2]-z)**2+(p[:,0]-(.045 if s=='L' else -.045))**2)).mean()*60
    k=0
    for s in 'LR':
        W=c['task']['vt']['f'+s]; F=torch.tensor([n in('an'+s,'to'+s) for n in nm])
        for b,a in [(p[1],q[0]) for p,q in zip(W,W[1:]) if q[0]<.4]: k=k+(win(t,b+.05,a-.045,.012)[:,None]*relu(.028-h[:,F])**2).mean()*4000
    l['振り出す足は床から離す']=k; l['助走の足']=e; st=torch.sigmoid((-.93-t)*60); v=(C[1:]-C[:-1])/dt; v=torch.cat([v,v[-1:]]); l['始めは立つ']=(st*((Q-g)**2).sum(1)).mean()*4+(st*(v**2).sum(1)).mean()*20
    rn=win(t,-.78,.10,.03); l['走る間は前へ']=(rn*(S[:,4:6]**2).sum(1)).mean()*6+((rn[1:]*rn[:-1])*relu(C[:-1,2]-C[1:,2]+.004)).mean()*40
def runup(T_,v,t0):
    """助走を技の前に足す。立つ→左・右→左で踏み込む、の3歩。時刻は技の時刻（踏み込みの足が着く時が約0秒）のまま、負の時刻で書く。
    歩の時間は接地0.17〜0.23秒・空中約0.05秒、歩幅は40→50→60cm と伸ばして加速する（8歳の走りとしての仮定）"""
    k=v/2.7; T_['v']=v; sz=T_['sp']['sz'] if 'sp' in T_ else -1.58
    z3=sz-.60*k; z2=z3-.50*k; zs=z2-.40*k; ST=[('L',-9,-.80,zs),('R',-9,-.56,zs),('L',-.51,-.28,z2),('R',-.23,-.055,z3)]; T_['steps']=ST; T_['t0']=t0
    def leg(s,hp,kn,an,to=0): return {'hpF'+s:hp,'kn'+s:kn,'an'+s:an,'to'+s:to}
    con=lambda s:leg(s,30,20,-2); mid=lambda s:leg(s,12,32,-14); off=lambda s:leg(s,-14,14,22,20); ear=lambda s:leg(s,0,64,15); swi=lambda s:leg(s,38,80,0); lat=lambda s:leg(s,46,44,0)
    arm=lambda fwd,a=30:dict([('shF'+fwd,a),('shF'+('L' if fwd=='R' else 'R'),-a-4)])
    hold=dict(LR(shA=8,el=72,fr=85),spine=2,hpAL=0,hpAR=0)
    P=[(-t0,dict(LR(hpF=0,kn=3,an=0,to=0,shF=0,shA=7,el=16,fr=75,hpA=1),spine=1)),(-.92,dict(LR(hpF=6,kn=12,an=-7,shF=2,el=24),spine=2)),(-.78,dict(hold,**leg('R',10,28,-16),**leg('L',18,46,8),**arm('R',14))),(-.56,dict(hold,**off('R'),**lat('L'),**arm('R',28))),
      (-.50,dict(con('L'),**ear('R'))),(-.39,dict(mid('L'),**swi('R'),**arm('L',4))),(-.28,dict(off('L'),**lat('R'),**arm('L'))),(-.225,dict(con('R'),**ear('L'))),(-.145,dict(mid('R'),**swi('L'),**arm('R',4))),(-.055,dict(off('R'),**lat('L'),**arm('R')))]
    p0=[(-t0,[0,.669,zs-.01]),(-.92,[0,.660,zs+.01]),(-.78,[0,.645,zs+.06]),(-.54,[0,.675,zs+.27*k]),(-.395,[0,.645,z2]),(-.255,[0,.68,z2+.28*k]),(-.145,[0,.65,z3]),(-.03,[0,.68,z3+.31*k])]
    o0=[(-t0,[0,0,0]),(-.92,[6,0,0]),(-.74,[15,0,0]),(-.4,[12,0,0]),(-.15,[7,0,0])]
    for k_,p_ in zip(('pose','pos','ori'),(P,p0,o0)): T_[k_]=p_+T_[k_]
    n_=round(T_['dur']/T_['knot']); T_['knot']=T_['dur']/n_; T_['dur']+=t0; vt=T_['vt']=dict(T_['vt']); 
    vt['fL']=[(.01,.17)]+vt['fL'][1:]   # 踏み込みの足
    for s in 'LR': vt['f'+s]=[(a,b) for q,a,b,_ in ST if q==s]+vt['f'+s]
    H_=T_['hand']; T_['hand']=[(-t0,.45,4,0,0),(-.95,.5,4,0,0),(-.75,.62,3,0,0),(-.1,.62,3,0,0)]+[e for e in H_ if e[0]>.05]
def start(fz,sz,t0,t1,v=2.7):
    """出発点：最後の一歩→片足で踏み込み、両足を前へ運ぶ→踏切板→離れる。(pose の鍵, pos の鍵, ori の鍵)"""
    za=fz-.20; zb=za-v*(t0-.17)
    return ([(0,dict(spine=2,hpFL=36,knL=30,anL=-4,hpFR=-10,knR=58,anR=22,hpAL=0,hpAR=0,shFL=-28,shFR=32,shAL=8,shAR=8,elL=70,elR=70,frL=85,frR=85)),(.06,dict(hpFL=18,knL=22,anL=-3,hpFR=24,knR=74)),
      (.17,dict(hpFL=-16,knL=12,anL=22,toL=20,hpFR=46,knR=62,shFL=-16,shFR=-26)),((.17+t0)/2,dict(hpFL=24,knL=54,anL=8,toL=0,hpFR=44,knR=50,anR=6,shFL=-34,shFR=-34,elL=28,elR=28)),
      (t0,LR(hpF=30,kn=22,an=8,shF=-4)),((t0+t1)/2,LR(hpF=24,kn=32,an=-6,shF=35)),(t1,LR(hpF=-2,kn=6,an=36,to=24,shF=86,el=10,fr=130))],
     [(0,[0,.67,zb-.17*v]),(.08,[0,.65,zb-.09*v]),(.17,[0,.705,zb]),((.17+t0)/2,[0,.745,(zb+za)/2]),(t0,[0,.74,za]),((t0+t1)/2,[0,.735,fz-.05]),(t1,[0,.83,fz+.10])],
     [(0,[4,0,0]),(.17,[2,0,0]),(t0,[0,0,0]),(t1,[9,0,0])])
def vault_goal(c):
    """開脚跳び：助走の最後の一歩→短いハードル→両足で踏み切る→跳び箱の奥に両手をついて肩を前へ送り出し突き放す→開脚して越える→上体を起こし着地→両手を上げて止まる"""
    t,D,Q,S=c['tm'],c['D'],c['Q'],c['S']; h,fn,X=c['h'],c['fn'],c['X']; l={}; nm=c['names']; sd=lambda m,s:m&torch.tensor([n.endswith(s) for n in nm]); col=c['cols'].index; ix=c['B'].ix; pw=c['pw']; g=c['guess']; palm=torch.tensor([float(n[:1]=='f' and n[:2]!='fr') for n in nm])   # 1＝指、0＝手のひら
    M=dict(hL=sd(c['hand'],'L'),hR=sd(c['hand'],'R'),fL=sd(c['foot'],'L'),fR=sd(c['foot'],'R')); e=0; z=0; up=0
    for k,ws in c['task']['vt'].items():
        W=win3(t,ws,.015); w2=sum(((t>a-.012)&(t<b+.012)).float() for a,b in ws)
        Wp=W[:,None]*(torch.ones(len(nm)) if k[0]!='h' else palm)+(win3(t,[(ws[0][0],ws[0][1]-.055)],.015)[:,None]*(1-palm) if k[0]=='h' else 0)   # 手は、手のひらのつけ根から先に離れ、指先が最後まで押す
        e=e+((Wp[:,M[k]]*(h[:,M[k]]-.005)**2).mean()*700 if k[0]=='h' else (W*relu(h[:,M[k]].min(1).values-.003)**2).mean()*3000)
        w3=sum(win(t,a-.05,b+.05,.03) for a,b in ws).clamp(0,1); z=z+((1-w2)[:,None]*fn[:,M[k]]).sum(1).mean()*10; up=up+((1-w3)[:,None]*relu(.03-h[:,M[k]])).mean()*15
    l['手足をつく']=e; l['つく順番']=z+up; o=~(c['hand']|c['foot']); l['ほかはつかない']=(fn*o).sum(1).mean()*10+(relu(.02-h[:,o])).mean()*40
    H=VS['box'][3]; near=((X[:,:,2]>-.04)&(X[:,:,2]<.10)&(t[:,None]<.65)).float()*c['hand']; l['手は箱の上を通る']=(near*relu(H+.03-X[:,:,1])).sum(1).mean()*4
    hw=win(t,.64,.80,.02); shw=win(t,.70,.80,.02); by=win(t,.33,.44,.012); ld=torch.sigmoid((t-1.14)*60); st=win(t,.03,.13,.02)
    for s_,sx in(('L',1),('R',-1)):
        w=pw[:,ix['wr'+s_]]; sh=pw[:,ix['sh'+s_]]; a=pw[:,ix['an'+s_]]
        l['手の場所'+s_]=(hw*((w[:,0]-sx*.11)**2+(w[:,2]-.53)**2)).mean()*70
        l['肩を前へ'+s_]=(shw*relu((w[:,2]+.03)-sh[:,2])**2).mean()*90
        l['足の場所'+s_]=(by*((a[:,0]-sx*.05)**2+(a[:,2]+.62)**2)).mean()*60+(ld*((a[:,0]-sx*.085)**2+(a[:,2]-1.50)**2)).mean()*25
    l['脚は交差しない']=apart(c,torch.sigmoid((t-.28)*40))
    l['最後の一歩']=(st*(pw[:,ix['anL'],2]+1.58)**2).mean()*40; takeoff(c,l,.32,.455); look(c,l); run_up(c,l)
    n=14; l['止まる']=((Q[-n:]-g[-n:])**2).sum(1).mean()*4+(S[-n:,3]**2).mean()*20+((c['c'][-n:]-c['c'][-1])**2).sum(1).mean()*200
    l['まっすぐ']=(S[:,0]**2).mean()*4+(S[:,4:6]**2).sum(1).mean()*1.
    v=(c['c'][1:]-c['c'][:-1])/c['dt']; vr=win(t,-.02,.03,.015)[:-1]; l['助走の速さ']=(vr*(v[:,2]-c['task']['v'])**2).sum()/vr.sum()*2
    op=win(t,.66,.95,.03); l['脚を開く']=(op*(relu(40*D-Q[:,col('hpAL')])**2+relu(40*D-Q[:,col('hpAR')])**2)).mean()*8+(op*(relu(Q[:,col('knL')]-14*D)**2+relu(Q[:,col('knR')]-14*D)**2)).mean()*5+(op*(relu(26*D-Q[:,col('anL')])**2+relu(26*D-Q[:,col('anR')])**2)).mean()*4
    # 利用者の指摘（2027-01-02）：手をつき体を前に運ぶ／腹筋の力で足を前に出す／手先の角度
    hipz=pw[:,0,2]; wz=(pw[:,ix['wrL'],2]+pw[:,ix['wrR'],2])/2; vz=torch.cat([v[:1,2],v[:,2]]); l['体を前へ運ぶ']=(win(t,.77,.83,.012)*relu(wz-.05-hipz)**2).mean()*200+(win(t,.62,.82,.02)*relu(1.9-vz)**2).mean()*4
    az=(pw[:,ix['anL'],2]+pw[:,ix['anR'],2])/2; l['足を前へ出す']=(win(t,.86,1.03,.02)*relu(.40-(az-hipz))**2).mean()*60+(win(t,.80,.95,.02)*(relu(80*D-Q[:,col('hpFL')])**2+relu(80*D-Q[:,col('hpFR')])**2)).mean()*3+(win(t,1.0,1.10,.02)*relu(S[:,3]-14*D)**2).mean()*6
    l['手首']=sum((relu(-85*D-Q[:,col('wr'+s_)])**2).mean()*300+(win(t,.91,1.1,.02)*relu(-22*D-Q[:,col('wr'+s_)])**2).mean()*6 for s_ in 'LR')
    ft=c['foot']; l['着地の直前']=(win(t,1.078,1.105,.008)*relu(h[:,ft].min(1).values-.008)**2).mean()*6e4
    lg=torch.tensor([n[:2] in('hp','kn','an','to') for n in nm]); nb=((X[:,:,2]>-.05)&(X[:,:,2]<.85)&(X[:,:,1]<H+.03)).float()*lg; l['脚は箱の外']=(nb*relu(.20-X[:,:,0].abs())**2).sum(1).mean()*300
    l['やわらかく着地']=(win(t,1.10,1.35,.02)*relu(fn.sum(1)-3.)**2).mean()*3
    l['腰を高く']=(win(t,.66,.90,.02)*relu(.86-pw[:,0,1])**2).mean()*35
    l['腕で支える']=(hw*(relu(Q[:,col('elL')]-18*D)**2+relu(Q[:,col('elR')]-18*D)**2)).mean()*5+(win(t,.66,.78,.02)*relu(.35-(fn*c['hand']).sum(1))**2).mean()*4
    # 着地はひざを適度に曲げて止め、深く潰れすぎない
    lnd=win(t,1.11,1.45,.03); l['着地でつぶれない']=(lnd*relu(.49-pw[:,0,1])**2).mean()*40+(lnd*(relu(Q[:,col('knL')]-72*D)**2+relu(Q[:,col('knR')]-72*D)**2)).mean()*4
    # 着地後に上体を起こして立つ
    fin=win(t,1.85,2.45,.05); l['決めポーズ腕']=(fin*((Q[:,col('shFL')]-138*D)**2+(Q[:,col('shFR')]-138*D)**2+(Q[:,col('shAL')]-20*D)**2+(Q[:,col('shAR')]-20*D)**2)).mean()*4
    return l
def contacts(c,VT,l,only=None):
    """手足をつく区間（VT：手足→[(始まり, 終わり)]）を守らせる。only＝手足のほかがついてよい時刻の重み（None＝いつもだめ）"""
    t,h,fn=c['tm'],c['h'],c['fn']; nm=c['names']; sd=lambda m,s:m&torch.tensor([n.endswith(s) for n in nm]); palm=torch.tensor([float(n[:1]=='f' and n[:2]!='fr') for n in nm]); e=0; z=0; up=0
    M=dict(hL=sd(c['hand'],'L'),hR=sd(c['hand'],'R'),fL=sd(c['foot'],'L'),fR=sd(c['foot'],'R'))
    for k,ws in VT.items():
        W=win3(t,ws,.015); w2=sum(((t>a-.012)&(t<b+.012)).float() for a,b in ws)
        if k[0]=='h': Wp=W[:,None]*palm+win3(t,[(a,b-.055) for a,b in ws],.015)[:,None]*(1-palm); e=e+(Wp[:,M[k]]*(h[:,M[k]]-.005)**2).mean()*700
        else: e=e+(W*relu(h[:,M[k]].min(1).values-.003)**2).mean()*3000
        w3=sum(win(t,a-.05,b+.05,.03) for a,b in ws).clamp(0,1); z=z+((1-w2)[:,None]*fn[:,M[k]]).sum(1).mean()*10; up=up+((1-w3)[:,None]*relu(.03-h[:,M[k]])).mean()*15
    o=~(c['hand']|c['foot']); ng=1-(only if only is not None else 0*t); l['手足をつく']=e; l['つく順番']=z+up; l['ほかはつかない']=(ng[:,None]*fn*o).sum(1).mean()*10+(ng[:,None]*relu(.02-h[:,o])).mean()*40; return M
def places(c,l,sp):
    """手・足の場所。sp＝dict(hx,hz,hw 手, fz,fw 踏み切り, lz,lt 着地, sz,sw 最後の一歩, v 助走の速さ)"""
    t,D,Q,S,pw,g=c['tm'],c['D'],c['Q'],c['S'],c['pw'],c['guess']; ix=c['B'].ix; col=c['cols'].index; hw=win(t,*sp['hw'],.02); by=win(t,*sp['fw'],.02); ld=torch.sigmoid((t-sp['lt']-.03)*60); st=win(t,*sp['sw'],.02); fn=c['fn']
    for s_,sx in(('L',1),('R',-1)):
        w=pw[:,ix['wr'+s_]]; a=pw[:,ix['an'+s_]]; l['手の場所'+s_]=(hw*((w[:,0]-sx*sp['hx'])**2+(w[:,2]-sp['hz'])**2)).mean()*70
        l['足の場所'+s_]=(by*((a[:,0]-sx*.05)**2+(a[:,2]-sp['fz'])**2)).mean()*60+(ld*((a[:,0]-sx*.085)**2+(a[:,2]-sp['lz'])**2)).mean()*45
        l['手首'+s_]=(relu(-85*D-Q[:,col('wr'+s_)])**2).mean()*300+(win(t,sp['hw'][1]+.10,sp['lt'],.02)*relu(-22*D-Q[:,col('wr'+s_)])**2).mean()*6
    l['脚は交差しない']=apart(c,torch.sigmoid((t-.28)*40))
    l['最後の一歩']=(st*(pw[:,ix['anL'],2]-sp['sz'])**2).mean()*40; n=14; l['止まる']=((Q[-n:]-g[-n:])**2).sum(1).mean()*4+((S[-n:,3]-g.new_tensor(sp.get('turn',0.)))**2).mean()*20+((c['c'][-n:]-c['c'][-1])**2).sum(1).mean()*200
    l['まっすぐ']=(S[:,0]**2).mean()*4+(S[:,4:6]**2).sum(1).mean(); v=(c['c'][1:]-c['c'][:-1])/c['dt']; vr=win(t,-.02,.03,.015)[:-1]; l['助走の速さ']=(vr*(v[:,2]-c['task']['v'])**2).sum()/vr.sum()*2; takeoff(c,l,*next(w for w in c['task']['vt']['fR'] if .3<w[0]<.4),**sp.get('to',{})); look(c,l); run_up(c,l)
    l['着地の直前']=(win(t,sp['lt']-.022,sp['lt']+.005,.008)*relu(c['h'][:,c['foot']].min(1).values-.008)**2).mean()*6e4
    l['やわらかく着地']=(win(t,sp['lt'],sp['lt']+.25,.02)*relu(fn.sum(1)-3.)**2).mean()*3; lnd=win(t,sp['lt'],sp['lt']+.35,.03); l['着地でつぶれない']=(lnd*relu(.45-pw[:,0,1])**2).mean()*40
    fin=win(t,sp['pose'],99.,.05); l['決めポーズ腕']=(fin*((Q[:,col('shFL')]-138*D)**2+(Q[:,col('shFR')]-138*D)**2+(Q[:,col('shAL')]-20*D)**2+(Q[:,col('shAR')]-20*D)**2)).mean()*4; return v
def tuck_goal(c):
    """かかえ込み跳び：両足で踏み切る→跳び箱に手をつく→ひざを胸へ引きつけ、両腕の間に脚を通す→体を起こして着地"""
    t,D,Q,S,pw,fn=c['tm'],c['D'],c['Q'],c['S'],c['pw'],c['fn']; l={}; ix=c['B'].ix; col=c['cols'].index; contacts(c,c['task']['vt'],l); v=places(c,l,c['task']['sp']); hz=pw[:,0,2]
    tk=win(t,.76,.90,.03); l['かかえこむ']=sum((tk*(relu(112*D-Q[:,col('hpF'+s)])**2+relu(125*D-Q[:,col('kn'+s)])**2+relu(Q[:,col('an'+s)]-5*D)**2)).mean()*4 for s in 'LR')
    th=win(t,.70,1.0,.03); l['脚は腕の間']=sum((th*(relu(sx*pw[:,ix[j+s],0]-.07)**2+relu(.03-sx*pw[:,ix[j+s],0])**2)).mean()*150 for s,sx in(('L',1),('R',-1)) for j in('kn','an'))
    vz=torch.cat([v[:1,2],v[:,2]]); wz=(pw[:,ix['wrL'],2]+pw[:,ix['wrR'],2])/2; l['体を前へ運ぶ']=(win(t,.62,.78,.02)*relu(1.9-vz)**2).mean()*4+(win(t,.74,.79,.012)*relu(wz-.05-hz)**2).mean()*200
    l['腰を高く']=(win(t,.66,.88,.02)*relu(.92-pw[:,0,1])**2).mean()*35; l['腕で支える']=sum((win(t,.62,.77,.02)*relu(Q[:,col('el'+s)]-22*D)**2).mean()*5 for s in 'LR')+(win(t,.65,.75,.02)*relu(.35-(fn*c['hand']).sum(1))**2).mean()*4
    l['体を起こす']=(win(t,.98,1.08,.02)*relu(S[:,3]-16*D)**2).mean()*6; return l
def roll_over_goal(c):
    """台上前転：両足で踏み切り腰を高く上げる→手前に手をつく→あごを引いて頭の後ろ・背中・腰の順に転がる→足から下りる"""
    t,D,Q,S,pw,fn,h=c['tm'],c['D'],c['Q'],c['S'],c['pw'],c['fn'],c['h']; l={}; col=c['cols'].index; contacts(c,c['task']['vt'],l,win(t,.96,1.62,.02)); places(c,l,c['task']['sp'])
    l['腰を高く']=(win(t,.84,1.0,.02)*relu(1.02-pw[:,0,1])**2).mean()*35; l['頭の後ろがふれる']=(win(t,1.02,1.10)*relu(h[:,c['bh']].min(1).values-.006)**2).mean()*3e3; l['頭に体重をのせない']=(relu((fn*c['head']).sum(1)-.25)**2).mean()*6
    X=c['X']; H=VS['box'][3]; arm=torch.tensor([n[:2] in('fr','wr','el') or n[:1]=='f' for n in c['names']]); up=win(t,.62,1.24,.015)[:,None]*arm; l['腕は箱の上']=(up*relu(H+.004-X[:,:,1])).sum(1).mean()*6+(up*relu(H+.004-X[:,:,1])**2).sum(1).mean()*400
    l['離れない']=(win(t,.76,1.52,.02)*(relu(h.min(1).values-.002)*60+relu(.35-fn.sum(1))**2*8)).mean(); l['かかえる']=sum((win(t,1.26,1.46,.03)*(relu(108*D-Q[:,col('hpF'+s)])**2+relu(110*D-Q[:,col('kn'+s)])**2)).mean()*2 for s in 'LR'); return l
def LR(**k): return {a+s:v for a,v in k.items() for s in 'LR'}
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
 'nawa':dict(name='縄跳び（前とび）',dur=ROPE['P'],rope=dict(P=ROPE['P'],tb=ROPE['tb']-.010,R=.905,out=.04),cyc=1,even=0,rep=6,fps=100,knot=.04,asm=.012,tq=.08,smooth=.5,goal=rope_goal,
  cols=['spine','spine2','chest','neck','head','shF','shA','shR','el','fr','wr','wrZ','hpF','hpA','hpR','kn','an','to'],
  gw=dict(shF=.3,shA=.3,shR=.3,el=.3,fr=.8,wr=.2,wrZ=.2,to=.5),
  pose=[(0,dict(hpF=8,hpA=0,hpR=-3,kn=14,an=24,to=24,spine=2,neck=0,shF=-8,shA=16,shR=-26,el=84,fr=65,wr=-10,wrZ=6)),
   (.14,dict(hpF=16,kn=26,an=10,to=18,wr=-4,wrZ=20)),
   (.285,dict(hpF=4,kn=6,an=34,to=28,wr=-18,wrZ=8)),
   (.382,dict(hpF=6,kn=8,an=36,to=0,wr=-22,wrZ=-6)),
   (.48,dict(hpF=8,hpA=0,hpR=-3,kn=14,an=24,to=24,wr=-10,wrZ=6))],
  pos=[(0,[0,.695,0]),(.14,[0,.665,0]),(.285,[0,.715,0]),(.382,[0,.758,0]),(.48,[0,.695,0])],ori=[(0,[4,0,0]),(.48,[4,0,0])]),
 'kaikyaku':dict(name='開脚跳び',dur=2.45,free=1,even=0,fps=80,knot=.045,wf=3.,asm=.015,tq=.03,smooth=.4,smb=.25,wrlo=-88,scene=VS,goal=vault_goal,vt=VT,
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
   (.82,dict(hpFL=92,hpAL=44,knL=6,anL=36,hpFR=92,hpAR=44,knR=6,anR=36,shFL=40,shFR=40,wrL=-55,wrR=-55,spine=6,spine2=4)),
   (.96,dict(hpFL=80,hpAL=28,knL=6,anL=26,hpFR=80,hpAR=28,knR=6,anR=26,hpRL=-6,hpRR=-6,shFL=58,shFR=58,wrL=0,wrR=0,frL=100,frR=100,spine=4,spine2=2,neck=-4)),
   (1.11,dict(hpFL=32,hpAL=4,knL=20,anL=6,hpFR=32,hpAR=4,knR=20,anR=6,shFL=68,shFR=68,spine=6,spine2=3)),
   (1.26,dict(hpFL=62,knL=62,anL=-14,hpFR=62,knR=62,anR=-14,shFL=72,shFR=72,spine=8,spine2=4)),
   (1.55,dict(hpFL=28,knL=28,anL=-8,hpFR=28,knR=28,anR=-8,shFL=105,shFR=105,shAL=16,shAR=16,elL=12,elR=12,spine=3,spine2=1,neck=0)),
   (1.88,dict(hpFL=0,knL=2,anL=0,hpFR=0,knR=2,anR=0,hpAL=2,hpAR=2,shFL=138,shFR=138,shAL=20,shAR=20,frL=80,frR=80,elL=8,elR=8,spine=0,spine2=0)),
   (2.45,{})],
  pos=[(0,[0,.67,-1.64]),(.12,[0,.64,-1.28]),(.25,[0,.70,-.89]),(.38,[0,.67,-.54]),(.48,[0,.73,-.25]),(.63,[0,.86,.16]),(.73,[0,.90,.43]),(.82,[0,.91,.65]),(.96,[0,.86,.98]),(1.11,[0,.64,1.34]),(1.26,[0,.52,1.42]),(1.55,[0,.61,1.44]),(1.88,[0,.669,1.45]),(2.45,[0,.669,1.45])],
  ori=[(0,[8,0,0]),(.18,[8,0,0]),(.32,[4,0,0]),(.48,[18,0,0]),(.63,[58,0,0]),(.73,[56,0,0]),(.82,[42,0,0]),(.96,[22,0,0]),(1.11,[14,0,0]),(1.26,[18,0,0]),(1.55,[6,0,0]),(1.88,[0,0,0]),(2.45,[0,0,0])]),
 'nijuu':dict(name='二重跳び',dur=.62,rp=RP['nijuu'],rope=dict(P=.31,tb=RP['nijuu']['tb']-.008,R=.925,out=.04,warp=[.32,.415,.62]),cyc=1,even=0,rep=5,fps=100,knot=.039,wf=3.,asm=.012,tq=.06,smooth=.5,goal=step_goal,
  cols=['spine','spine2','chest','neck','head','shF','shA','shR','el','fr','wr','wrZ','hpF','hpA','hpR','kn','an','to'],gw=dict(shF=.3,shA=.3,shR=.3,el=.3,fr=.8,wr=.2,wrZ=.2,to=.5),
  pose=[(0,dict(hpF=18,hpA=0,hpR=-3,kn=24,an=18,to=20,spine=2,neck=0,shF=-8,shA=16,shR=-26,el=84,fr=65,wr=-10,wrZ=6)),(.11,dict(hpF=40,kn=58,an=-8,to=15)),(.22,dict(hpF=6,kn=8,an=38,to=28)),(.42,dict(hpF=22,kn=34,an=34,to=0)),(.62,dict(hpF=18,kn=24,an=18,to=20))],
  pos=[(0,[0,.685,0]),(.11,[0,.60,0]),(.22,[0,.715,0]),(.42,[0,.895,0]),(.62,[0,.685,0])],ori=[(0,[5,0,0]),(.62,[5,0,0])]),
 'sanjuu':dict(name='三重跳び',dur=.68,rp=RP['sanjuu'],rope=dict(P=.68/3,tb=.440,R=.925,out=.04,warp=[1.35,.44,.68]),cyc=1,even=0,rep=5,fps=100,knot=.04,wf=3.,asm=.012,tq=.06,smooth=.5,goal=step_goal,
  cols=['spine','spine2','chest','neck','head','shF','shA','shR','el','fr','wr','wrZ','hpF','hpA','hpR','kn','an','to'],gw=dict(shF=.3,shA=.3,shR=.3,el=.3,fr=.8,wr=.2,wrZ=.2,to=.5),
  pose=[(0,dict(hpF=20,hpA=0,hpR=-3,kn=26,an=18,to=20,spine=3,neck=0,shF=-8,shA=16,shR=-26,el=84,fr=65,wr=-10,wrZ=6)),(.11,dict(hpF=46,kn=64,an=-10,to=15)),(.22,dict(hpF=6,kn=8,an=38,to=28)),(.45,dict(hpF=36,kn=46,an=30,to=0)),(.68,dict(hpF=20,kn=26,an=18,to=20))],
  pos=[(0,[0,.685,0]),(.11,[0,.585,0]),(.22,[0,.715,0]),(.45,[0,.955,0]),(.68,[0,.685,0])],ori=[(0,[6,0,0]),(.68,[6,0,0])]),
 'kakeashi':dict(name='駆け足跳び',dur=.84,rp=RP['kakeashi'],rope=dict(P=.42,tb=RP['kakeashi']['tb']-.016,R=.907,out=.04),cyc=1,even=0,rep=4,fps=100,knot=.042,wf=2.,asm=.012,tq=.06,smooth=.5,goal=step_goal,
  cols=['spine','spine2','chest','neck','head','shF','shA','shR','el','fr','wr','wrZ']+[a+s for s in 'LR' for a in('hpF','hpA','hpR','kn','an','to')],gw=dict(shF=.3,shA=.3,shR=.3,el=.3,fr=.8,wr=.2,wrZ=.2,to=.5),
  pose=[(0,dict(spine=2,neck=0,shF=-8,shA=16,shR=-26,el=84,fr=65,wr=-10,wrZ=6,hpFL=18,knL=20,anL=16,toL=18,hpFR=30,knR=62,anR=12,toR=0,hpAL=0,hpAR=0,hpRL=-3,hpRR=-3)),(.11,dict(hpFL=18,knL=32,anL=2,hpFR=46,knR=78)),(.22,dict(hpFL=-2,knL=8,anL=36,toL=26,hpFR=46,knR=66,anR=8)),(.32,dict(hpFL=8,knL=36,anL=26,toL=0,hpFR=30,knR=34,anR=16)),
   (.42,dict(hpFL=30,knL=62,anL=12,hpFR=18,knR=20,anR=16,toR=18)),(.53,dict(hpFL=46,knL=78,hpFR=18,knR=32,anR=2)),(.64,dict(hpFL=46,knL=66,anL=8,hpFR=-2,knR=8,anR=36,toR=26)),(.74,dict(hpFL=30,knL=34,anL=16,hpFR=8,knR=36,anR=26,toR=0)),(.84,dict(hpFL=18,knL=20,anL=16,toL=18,hpFR=30,knR=62,anR=12))],
  pos=[(0,[0,.69,0]),(.11,[.01,.655,0]),(.22,[0,.715,0]),(.32,[0,.755,0]),(.42,[0,.69,0]),(.53,[-.01,.655,0]),(.64,[0,.715,0]),(.74,[0,.755,0]),(.84,[0,.69,0])],ori=[(0,[5,0,0]),(.84,[5,0,0])]),
 'kakaekomi':dict(name='かかえ込み跳び',dur=2.45,free=1,even=0,fps=80,knot=.045,wf=3.,asm=.015,tq=.03,smooth=.4,smb=.25,wrlo=-88,scene=dict(**board(-.45),box=(0.,.35,.40,.60)),goal=tuck_goal,   # 跳び箱は横向き（長い方を左右に）
  vt=dict(fL=[(.02,.14),(.32,.455),(1.08,9)],fR=[(.32,.455),(1.08,9)],hL=[(.62,.79)],hR=[(.62,.79)]),sp=dict(hx=.17,hz=.12,hw=(.63,.77),fz=-.79,fw=(.33,.44),lz=.99,lt=1.08,sz=-1.75,sw=(.03,.13),v=2.8,pose=1.85),
  cols=['spine','spine2','chest','neck','head','spineZ','spine2Z','spineY','spine2Y','chestY']+[a+s for s in 'LR' for a in('shF','shA','shR','el','fr','wr','hpF','hpA','hpR','kn','an','to')],gw=dict(fr=.5,wr=.5,to=.3,an=.4,shR=.7),
  pose=[(0,dict(spine=3,hpFL=40,knL=34,anL=-4,hpFR=-10,knR=58,anR=22,hpAL=0,hpAR=0,shFL=-28,shFR=32,shAL=8,shAR=8,elL=78,elR=78,frL=85,frR=85)),
   (.08,dict(hpFL=30,knL=18,anL=-3,hpFR=8,knR=80)),(.18,dict(hpFL=-6,knL=14,anL=22,toL=22,hpFR=54,knR=72,shFL=28,shFR=-22)),(.26,dict(hpFL=18,knL=45,anL=14,toL=0,hpFR=44,knR=48,anR=6,shFL=-32,shFR=-32,elL=30,elR=30)),
   (.34,LR(hpF=34,kn=24,an=0,shF=-18)),(.41,LR(hpF=38,kn=36,an=-8,shF=32)),(.48,LR(hpF=2,kn=6,an=36,to=24,shF=88,el=12,fr=148)),
   (.62,dict(LR(hpF=42,kn=30,to=0,an=25,shF=100,shA=12,el=8,fr=160,wr=-60),spine=12,spine2=8,neck=-18)),(.70,dict(LR(hpF=88,kn=100,an=5,shF=72,wr=-78),spine=22,spine2=14)),(.78,LR(hpF=122,kn=134,an=-5,shF=48,wr=-60)),(.88,dict(LR(hpF=122,kn=126,an=-5,shF=45,shA=22,wr=-15,fr=110),spine=18,spine2=12,neck=-8)),(.98,dict(LR(hpF=82,kn=62,an=0,shF=55,wr=0),spine=8,spine2=4,neck=0)),
   (1.08,LR(hpF=42,kn=22,an=4,shF=65)),(1.24,dict(LR(hpF=66,kn=66,an=-15,shF=72),spine=8,spine2=4)),(1.55,dict(LR(hpF=28,kn=28,an=-8,shF=105,shA=16,el=12),spine=3,spine2=1)),(1.88,dict(LR(hpF=0,hpA=2,kn=2,an=0,shF=138,shA=20,el=8,fr=80),spine=0,spine2=0)),(2.45,{})],
  pos=[(0,[0,.67,-1.87]),(.12,[0,.64,-1.51]),(.25,[0,.70,-1.12]),(.38,[0,.67,-.77]),(.48,[0,.74,-.48]),(.62,[0,.90,-.10]),(.70,[0,.95,.10]),(.78,[0,.97,.27]),(.92,[0,.90,.56]),(1.08,[0,.64,.90]),(1.24,[0,.50,1.0]),(1.55,[0,.61,1.03]),(1.88,[0,.669,1.04]),(2.45,[0,.669,1.04])],
  ori=[(0,[8,0,0]),(.18,[8,0,0]),(.32,[4,0,0]),(.48,[18,0,0]),(.62,[58,0,0]),(.70,[56,0,0]),(.78,[44,0,0]),(.92,[22,0,0]),(1.08,[12,0,0]),(1.24,[18,0,0]),(1.55,[6,0,0]),(1.88,[0,0,0]),(2.45,[0,0,0])]),
 'daijou':dict(name='台上前転',tie=25.,dur=3.0,free=1,even=1,fps=60,knot=.055,wf=3.,asm=.02,tq=.03,smooth=.5,smb=.3,wrlo=-88,scene=VS,goal=roll_over_goal,
  vt=dict(fL=[(.02,.15),(.34,.49),(1.70,9)],fR=[(.34,.49),(1.70,9)],hL=[(.74,1.16)],hR=[(.74,1.16)]),sp=dict(hx=.12,hz=.17,hw=(.76,1.08),fz=-.56,fw=(.35,.475),lz=1.14,lt=1.70,sz=-1.50,sw=(.03,.14),v=2.3,to=dict(ahead=.16,vy=1.7),pose=2.45,turn=2*3.14159265),
  cols=['spine','spine2','chest','neck','head','spineZ','spine2Z','spineY','spine2Y','chestY']+[a+s for s in 'LR' for a in('shF','shA','shR','el','fr','wr','hpF','hpA','hpR','kn','an','to')],gw=dict(fr=.5,wr=.5,to=.3,an=.4,shR=.7),
  pose=[(0,dict(spine=3,hpFL=40,knL=34,anL=-4,hpFR=-10,knR=58,anR=22,hpAL=0,hpAR=0,shFL=-28,shFR=32,shAL=8,shAR=8,elL=78,elR=78,frL=85,frR=85)),
   (.08,dict(hpFL=30,knL=18,anL=-3,hpFR=8,knR=80)),(.18,dict(hpFL=-6,knL=14,anL=22,toL=22,hpFR=54,knR=72,shFL=28,shFR=-22)),(.26,dict(hpFL=18,knL=45,anL=14,toL=0,hpFR=44,knR=48,anR=6,shFL=-32,shFR=-32,elL=30,elR=30)),
   (.38,LR(hpF=34,kn=24,an=0,shF=-18)),(.47,LR(hpF=38,kn=36,an=-8,shF=32)),(.56,LR(hpF=2,kn=6,an=36,to=24,shF=88,el=12,fr=148)),
   (.74,dict(LR(hpF=66,kn=14,to=0,an=30,shF=118,el=15,fr=160,wr=-55,shR=10),spine=16,spine2=10,neck=8)),(.92,dict(LR(hpF=92,kn=24,an=25,shF=130,el=45,wr=-70,shR=20),spine=26,spine2=18,chest=10,neck=38,head=14)),(1.08,dict(LR(hpF=102,kn=46,an=20,shF=128,el=88,wr=-55),spine=30,spine2=22,chest=11,neck=46,head=20)),
   (1.24,LR(hpF=116,kn=96,an=10,shF=112,el=70,wr=-15,fr=100)),(1.42,dict(LR(hpF=118,kn=118,an=0,shF=82,el=35,wr=0,shR=0),neck=32,head=12)),(1.56,dict(LR(hpF=98,kn=78,an=5,shF=72,el=25),spine=22,spine2=14,chest=6,neck=12,head=4)),(1.70,dict(LR(hpF=68,kn=36,an=4,shF=75,el=18),spine=14,spine2=8,neck=0,head=0)),
   (1.88,dict(LR(hpF=92,kn=88,an=-18,shF=80),spine=14,spine2=8,chest=2)),(2.2,dict(LR(hpF=32,kn=34,an=-10,shF=108,shA=16,el=12,fr=90),spine=4,spine2=2,chest=0)),(2.5,dict(LR(hpF=0,hpA=2,kn=2,an=0,shF=138,shA=20,el=8,fr=80),spine=0,spine2=0)),(3.0,{})],
  pos=[(0,[0,.67,-1.38]),(.13,[0,.64,-1.12]),(.28,[0,.72,-.83]),(.45,[0,.68,-.58]),(.56,[0,.79,-.40]),(.74,[0,1.0,-.14]),(.92,[0,1.07,.10]),(1.08,[0,.97,.31]),(1.24,[0,.77,.52]),(1.42,[0,.72,.71]),(1.56,[0,.77,.87]),(1.70,[0,.65,1.02]),(1.88,[0,.43,1.12]),(2.2,[0,.60,1.18]),(2.5,[0,.669,1.19]),(3.0,[0,.669,1.19])],
  ori=[(0,[8,0,0]),(.18,[8,0,0]),(.38,[6,0,0]),(.56,[24,0,0]),(.74,[74,0,0]),(.92,[116,0,0]),(1.08,[168,0,0]),(1.24,[236,0,0]),(1.42,[298,0,0]),(1.56,[334,0,0]),(1.70,[353,0,0]),(1.88,[384,0,0]),(2.2,[368,0,0]),(2.5,[360,0,0]),(3.0,[360,0,0])]),
}

# 手の演技（時刻, 握り, 指の開き, 前腕のひねりの足し分, 手首の曲げの足し分）。握り 0＝開く .35＝力の抜けた手 1＝軽いこぶし。ひねりは＋で手のひらが後ろ・下へ
_H=dict(
 zenten=[(0,.38,0,0,6),(.25,.45,0,10,12),(.55,.08,8,20,-10),(.8,0,9,0,0),(1.3,.05,6,0,0),(1.5,.42,1,-10,15),(1.72,.62,0,-25,8),(1.95,.30,2,15,-8),(2.15,.16,4,45,-14),(2.4,.40,1,25,14),(2.75,.36,0,4,8),(3.0,.38,0,0,6)],
 koten=[(0,.38,0,0,6),(.25,.46,0,15,12),(.5,.18,3,45,-10),(.78,.62,0,0,10),(1.02,.35,2,0,0),(1.25,.03,9,0,0),(1.9,.0,9,0,0),(2.12,.30,3,15,10),(2.35,.50,0,20,16),(2.7,.36,0,4,8),(3.0,.38,0,0,6)],
 sokuten=[(0,.10,5,0,0),(.3,.14,4,0,8),(.6,.05,9,0,-8),(.85,0,10,0,0),(1.5,0,10,0,0),(1.72,.34,2,10,18),(1.95,.24,3,20,-10),(2.3,.10,5,0,0),(2.8,.12,5,0,2)],
 nijuu=[(0,.97,0,0,0),(10,.97,0,0,0)], sanjuu=[(0,.97,0,0,0),(10,.97,0,0,0)], kakeashi=[(0,.97,0,0,0),(10,.97,0,0,0)],
 kakaekomi=[(0,.6,0,0,0),(.26,.55,0,0,0),(.44,.25,3,0,-4),(.60,.02,8,0,0),(.82,.04,7,0,0),(1.0,.25,3,0,4),(1.22,.14,4,15,-6),(1.6,.08,4,0,0),(2.45,.06,3,0,0)],
 daijou=[(0,.6,0,0,0),(.3,.55,0,0,0),(.52,.25,3,0,-4),(.70,.02,8,0,0),(1.16,.03,7,0,0),(1.34,.45,1,-10,12),(1.6,.3,2,10,-4),(1.85,.14,4,15,-6),(2.3,.08,4,0,0),(3.0,.06,3,0,0)],
 nawa=[(0,.97,0,0,0),(10,.97,0,0,0)],
 kaikyaku=[(0,.6,0,0,0),(.26,.55,0,0,0),(.44,.25,3,0,-4),(.60,.02,8,0,0),(0.84,.04,7,0,0),(1.02,.22,3,0,4),(1.22,.14,4,15,-6),(1.6,.08,4,0,0),(1.82,.06,3,0,0),(2.45,.06,3,0,0)],
 jump=[(0,.38,0,0,6),(.22,.55,0,10,10),(.48,.92,0,35,-18),(.66,.95,0,10,10),(.82,.60,0,-10,-18),(1.0,.22,4,20,-10),(1.2,.12,7,55,14),(1.36,.20,5,50,-14),(1.58,.48,0,15,14),(1.85,.38,0,2,7),(2.0,.38,0,0,6)])
for _k,_v in _H.items(): TASKS[_k]['hand']=_v
for id_,fz,sz,t0,t1,v,t2 in(('kaikyaku',-.62,-1.58,.32,.455,2.8,.6),('kakaekomi',-.79,-1.75,.32,.455,2.7,.6),('daijou',-.56,-1.50,.34,.49,2.2,.7)):
    T_=TASKS[id_]; P_=start(fz,sz,t0,t1,v)
    for k_,p_ in zip(('pose','pos','ori'),P_): T_[k_]=p_+[e for e in T_[k_] if e[0]>t2]
# 見る点：(時刻, 高さ m, 前後 m, へそを見る割合)。走り出しは手をつく所→走る間は踏切板→踏み込みから手をつく所→突き放す時に着地する所の先→前（docs/child-model.md「目線」）
def LK(hz,bz,lz,t1,t2): return [(-9,.60,hz,0),(-.95,.60,hz,0),(-.62,.12,bz,0),(-.22,.12,bz,0),(.02,.60,hz,0),(t1,.60,hz,0),(t2,.0,lz+.40,0),(1.16,.0,lz+.60,0),(1.60,.85,lz+3.0,0),(9,.95,lz+3.0,0)]
TASKS['kaikyaku']['look']=LK(.53,-.62,1.50,.58,.80); TASKS['kakaekomi']['look']=LK(.12,-.79,.99,.58,.80)
TASKS['daijou']['look']=[(-9,.60,.17,0),(-.95,.60,.17,0),(-.62,.12,-.56,0),(-.22,.12,-.56,0),(.02,.60,.17,0),(.70,.60,.20,0),(.86,.60,.20,1),(1.30,0,2.6,1),(1.46,0,2.6,0),(1.78,0,2.4,0),(2.2,.85,4.2,0),(9,.95,4.2,0)]
for id_,v,n_ in(('kaikyaku',2.7,24),('kakaekomi',2.6,24),('daijou',2.2,20)): runup(TASKS[id_],v,n_*TASKS[id_]['dur']/round(TASKS[id_]['dur']/TASKS[id_]['knot']))

# ---- チェストパス（時刻は手本動画の読み取り app/src/chestpass.notes.md。放す1.37秒）
# ボール：5号球（直径22cm・480g）。通り道を置き、手のひらをボールの面に当てさせ、ボールの重さと押し返しを体に返す
CP=dict(R=.11,m=.48,rel=1.37,T=.19,low=(.70,.465),V=(2.0,5.2))   # low：いちばん低い所（高さ, 前後）、V：放す時のボールの速さ（上, 前。8歳の値は見つからず仮定）
def cp_ball(t):
    """ボールの中心（実物 m）。(x,y,z)×時刻。押し出しは速さが滑らかに上がる曲線。放した後は放物線"""
    from scipy.interpolate import PchipInterpolator as P
    t=np.asarray(t,float); R_,T_,V=CP['rel'],CP['T'],np.array(CP['V']); lo=np.array(CP['low']); ts=R_-T_
    k=P([0,.28,.50,.80,.98,ts,9],np.array([[.885,.245],[.875,.25],[.80,.33],[.71,.44],lo,lo,lo]))(np.minimum(t,ts)); u=np.clip((t-ts)/T_,0,1); k=k+V*T_*(u**3-u**4/2)[:,None]
    d=np.maximum(t-R_,0)[:,None]; k=k+V*d-np.array([4.9,0])*d*d; return np.c_[0*t,k]
def cp_ext(t):
    e=.005; a=(cp_ball(t+e)-2*cp_ball(t)+cp_ball(t-e))/e**2; on=1/(1+np.exp((t-CP['rel']+.01)/.006)); return -CP['m']*(np.clip(a,-60,60)+[0,9.8,0])*on[:,None],cp_ball(t)
def cp_data(k):
    """ページで描くボール（人形の座標）。放すまでは通り道、放した後は速さから放物線で描く"""
    t=np.arange(int(CP['rel']*60)+2)/60; return dict(R=CP['R']*k,rel=CP['rel'],fps=60,p=np.round(cp_ball(t)[:,1:]*k,4).ravel().tolist(),at=np.round(cp_ball([CP['rel']])[0,1:]*k,4).tolist(),v=[v*k for v in CP['V']],g=9.8*k)
def cp_goal(c):
    """チェストパス：ボールを胸の前で持ち、下げながら一歩出て、脚→胴→腕の順に伸びて押し出す"""
    t,D,Q,S=c['tm'],c['D'],c['Q'],c['S']; X,h,fn,f,pw,Rw=c['X'],c['h'],c['fn'],c['foot'],c['pw'],c['Rw']; l={}; g=c['guess']; ix=c['B'].ix; col=c['cols'].index; nm=c['names']; T_=CP['rel']
    B=torch.tensor(cp_ball(t.numpy()),dtype=torch.float32); hold=torch.sigmoid((T_-.012-t)/.006); un=lambda v:v/v.norm(dim=-1,keepdim=True)
    l['始めと終わり']=((Q[:5]-g[:5])**2).sum(1).mean()*2+(S[:,[0]]**2).mean()*20
    l['足だけ']=fn[:,~f].sum(1).mean()*5; sd=lambda s:f&torch.tensor([n.endswith(s) for n in nm])
    a=1-win(t,.30,.53,.02); l['踏み出す足']=(a*relu(h[:,sd('L')].min(1).values-.002)**2).mean()*3e3+((1-a)[:,None]*fn[:,sd('L')]).sum(1).mean()*3
    l['後ろ足']=(relu(h[:,sd('R')].min(1).values-.002)**2).mean()*3e3
    to,an=pw[:,ix['toR']],pw[:,ix['anL']]; l['足の場所']=((to[:,2]-.11)**2+(to[:,0]+.07)**2).mean()*300+(torch.sigmoid((t-.53)*80)*((an[:,2]-.46)**2+(an[:,0]-.075)**2)).mean()*300
    e1=e2=e3=0
    k=lambda ts,v:torch.tensor(np.stack([np.interp(t.numpy(),ts,[w[i] for w in v]) for i in range(3)],1),dtype=torch.float32)
    TS=[0,.3,.7,1.17,1.27,1.345,1.37,1.43,1.55,1.8,2.6]; F_=[(.15,.9,.45),(.15,.9,.45),(.1,.15,1),(.1,.15,1),(.12,.55,.8),(.12,.75,.65),(.1,.5,.85),(-.1,-.1,1),(-.1,-.35,.95),(-.1,-.1,1),(-.1,0,1)]; N_=[(.6,-.1,.8),(.6,-.1,.8),(.85,.1,.45),(.85,.1,.45),(.65,-.1,.75),(.45,-.35,.85),(.2,-.7,.7),(-.5,-.75,.1),(-.8,-.5,-.1),(-.7,-.65,0),(-.55,-.8,0)]
    for s_,sx in(('R',1.),('L',-1.)):   # 向きは右手で書き、左は左右を返す
        w=ix['wr'+s_]; m_=torch.tensor([sx,1,1]); fv,nv=un(k(TS,F_))*m_,un(k(TS,N_))*m_; y,z=-Rw[:,w,:,1],Rw[:,w,:,2]; p=pw[:,w]+y*.045+z*.0145; d=p-B; r=d.norm(dim=1)
        e1=e1+(hold*((r-CP['R'])**2*1500+((-(d/r[:,None])-z)**2).sum(1)*.6)).mean(); e2=e2+(((y-fv)**2).sum(1)*.35+((z-nv)**2).sum(1)*.35).mean()
        q=pw[:,ix['el'+s_]]-pw[:,ix['sh'+s_]]; e3=e3+(hold*torch.sigmoid((1.2-t)*30)*relu(q[:,0]*-sx-.07)**2).mean()*60
        l['放した後'+s_]=(torch.sigmoid((t-1.50)*30)*((p-torch.stack([t*0-sx*.10,t*0+1.06,pw[:,ix['sh'+s_],2]+.40],1))**2).sum(1)).mean()*8
    l['手をボールに']=e1; l['手の向き']=e2; l['ひじは下']=e3
    if 'front' not in c['task']:   # 胴の前の面（ボールが入りやすい所）を細かく見る
        b_=c['B']; dn=np.array(b_.names)[b_.dom]; id_=np.nonzero(np.isin(dn,['pelvis','spine','spine2','chest','neck'])&(b_.V[:,2]>.03))[0][::3]; c['task']['front']=b_._bind(id_)
    w_,j_,l_=c['task']['front']; Y=((torch.einsum('tpkab,pkb->tpka',Rw[:,j_],l_)+pw[:,j_])*w_[None,:,:,None]).sum(2)
    body=torch.tensor([not(n[:2]=='wr' or(n[0]=='f' and n[:2]!='fr')) for n in nm]); l['ボールに当たらない']=(hold[:,None]*relu(CP['R']+.008-(X[:,body]-B[:,None]).norm(dim=2))**2).sum(1).mean()*2e3+(hold[:,None]*relu(CP['R']+.008-(Y-B[:,None]).norm(dim=2))**2).sum(1).mean()*3e3
    az=Rw[:,ix['anL'],1,2]; l['かかとからつく']=(win(t,.44,.56,.03)*relu(.06-az)**2).mean()*60+(torch.sigmoid((t-.64)*60)*az**2).mean()*60
    l['ボールの後ろに体']=(win(t,.6,1.17)*relu(S[:,2]-.215)**2).mean()*900
    l['沈みすぎない']=(relu(.56-S[:,1])**2).mean()*300
    l['顔は相手へ']=((S[:,3]+Q[:,[col(v) for v in('spine','spine2','chest','neck','head')]].sum(1)-2*D)**2).mean()*4+((S[:,4]+Q[:,[col(v) for v in('spineY','spine2Y','chestY','neckY')]].sum(1))**2).mean()*4
    v=(c['c'][2:,1]-c['c'][:-2,1])/c['dt']/2; l['止まる']=(torch.sigmoid((t[1:-1]-1.85)*30)*((c['c'][2:]-c['c'][:-2])/c['dt']/2).norm(dim=1)**2).mean()*3
    return l
TASKS['chest']=dict(name='チェストパス',dur=2.6,even=1,fps=75,knot=.04,wf=3.,asm=.015,tq=.03,smooth=.6,smb=.3,goal=cp_goal,ext=cp_ext,ball=cp_data,keep=.02,
  cols=['spine','spine2','chest','neck','head','spineY','spine2Y','chestY','neckY']+[a+s for s in 'LR' for a in('shF','shA','shR','el','fr','wr','wrZ','hpF','hpA','hpR','kn','an','to')],gw=dict(fr=.3,wr=.3,wrZ=.2,shR=.4,shF=.5,shA=.5,el=.5,to=.4),
  pose=[(0,dict(LR(hpF=14,kn=22,an=-10,hpR=-4,shF=12,shA=16,shR=20,el=118,fr=120,wr=-35),spine=3,spine2=2)),(.28,dict(LR(hpF=18,kn=30,an=-14))),(.42,dict(hpFL=42,knL=40,anL=0,hpFR=8,knR=34,anR=-16,spine=8,spine2=6,chest=3)),
    (.55,dict(LR(shF=10,el=95),hpFL=46,knL=24,anL=-2,hpFR=0,knR=36,anR=0,toR=25,spine=12,spine2=10,chest=5)),(.85,dict(hpFL=62,knL=58,anL=-14,hpFR=8,knR=52,anR=8,toR=40,spine=14,spine2=12,chest=6)),(1.15,dict(LR(el=85))),
    (1.30,dict(LR(shF=50,el=60),hpFL=48,knL=48,anL=-14,hpFR=-6,knR=36,anR=20,spine=8,spine2=7,chest=3)),(1.38,dict(LR(shF=80,el=14,fr=150,wr=-20),hpFL=36,knL=36,anL=-14,hpFR=-14,knR=24,anR=32,spine=3,spine2=2,chest=0)),
    (1.5,dict(LR(shF=92,el=6,fr=165,wr=30,shR=40),hpFL=28,knL=28,hpFR=-18,knR=18,anR=38,spine=0,spine2=0)),(1.8,dict(LR(wr=15))),(2.6,{})],
  pos=[(0,[0,.65,0]),(.28,[0,.635,.01]),(.42,[0,.61,.10]),(.55,[0,.60,.16]),(.85,[0,.57,.20]),(1.15,[0,.57,.205]),(1.30,[0,.585,.27]),(1.38,[0,.595,.33]),(1.5,[0,.60,.37]),(1.8,[0,.605,.37]),(2.6,[0,.605,.37])],
  ori=[(0,[4,0,0]),(.28,[5,0,0]),(.55,[12,0,0]),(.85,[18,0,0]),(1.15,[18,0,0]),(1.30,[12,0,0]),(1.38,[7,0,0]),(1.5,[3,0,0]),(2.6,[2,0,0])],
  hand=[(0,.10,8,0,0),(.3,.10,8,0,0),(1.28,.12,8,0,0),(1.345,.06,7,0,0),(1.40,.10,5,0,0),(1.6,.20,4,0,0),(2.0,.26,3,0,0),(2.6,.28,3,0,0)])
# ---- 大なわ（八の字とび）。時刻0＝縄が足の下を通る時、位置0＝縄の真ん中。ページの縮尺（身長1.34m）では1.047倍
def nawa_z(t,LH=1.49,T=1.6,V=1.53):
    """体の進み方：立って待つ→1.6秒で真ん中へ、だんだん速く→同じ速さで抜ける（app/src/longrope.html の crossTimes と同じ式）"""
    t=np.asarray(t,float); u=np.clip((t+T)/T,0,1); v0=max(.25,2*LH/T-V); return np.where(t>0,V*t,-LH+(v0*u+(LH/T*3-2*v0-V)*u*u+(v0+V-2*LH/T)*u**3)*T)
def cross_goal(c):
    """小走りで入る→片足で踏み切る→縄を越える→着地→小走りで抜ける"""
    t,D,Q,S,pw,h,fn,C=c['tm'],c['D'],c['Q'],c['S'],c['pw'],c['h'],c['fn'],c['c']; T_=c['task']; ix=c['B'].ix; col=c['cols'].index; nm=c['names']; f=c['foot']; g=c['guess']; dt=c['dt']; l={}; e=z=p=0; H,G=T_['legs']; O='L' if H=='R' else 'R'
    for s in 'LR':
        F=torch.tensor([n in('an'+s,'to'+s) for n in nm]); W=[k for k in T_['steps'] if k[0]==s]; on=sum(win(t,a+.012,b-.012,.01) for _,a,b,_ in W).clamp(0,1); w2=sum(((t>a-.006)&(t<b+.006)).float() for _,a,b,_ in W).clamp(0,1)
        e=e+(on*relu(h[:,F].min(1).values-.002)**2).mean()*5e3; z=z+((1-w2)[:,None]*fn[:,F]).sum(1).mean()*10; a_=pw[:,ix['an'+s]]
        for _,a,b,zz in W: p=p+(win(t,a+.02,min(b-.10,9),.01)*((a_[:,2]-zz)**2+(a_[:,0]-(.045 if s=='L' else -.045))**2)).mean()*(120 if zz<-1.3 else 40)
        for k,q in zip(W,W[1:]): z=z+(win(t,k[2]+.05,q[1]-.05,.012)[:,None]*relu(.022-h[:,F])**2).mean()*4000
        ed=sum(((t>a-.018)&(t<a)).float() for _,a,b,_ in W); e=e+(ed*relu(h[:,F].min(1).values-.010)**2).mean()*4e3
    l['足をつく']=e+fn[:,~f].sum(1).mean()*5; l['つかない足']=z; l['足の場所']=p; l['脚は交差しない']=apart(c)*.5
    l['縄の分だけ上がる']=(win(t,-.05,.05,.012)*relu(.085-h.min(1).values)**2).mean()*6e3
    Z=torch.tensor(nawa_z(t.numpy()),dtype=torch.float32); l['進む']=((C[:,2]-Z)**2).mean()*25+((C[2:,2]-2*C[1:-1,2]+C[:-2,2])**2).mean()/dt**4*2e-4
    st=torch.sigmoid((-1.66-t)*60); v=(C[1:]-C[:-1])/dt; v=torch.cat([v,v[-1:]]); l['始めは立つ']=(st*((Q-g)**2).sum(1)).mean()*4+(st*(v**2).sum(1)).mean()*20
    l['まっすぐ']=(S[:,0]**2).mean()*30+(S[:,5]**2).mean()*2+(S[:,4]**2).mean()*1.
    tr=S[:,3]+sum(Q[:,col(k)] for k in('spine','spine2','chest')); hd=tr+Q[:,col('neck')]+Q[:,col('head')]; yw=S[:,4]+sum(Q[:,col(k)] for k in('spineY','spine2Y','chestY','neckY'))
    l['顔は前']=((hd-3*D)**2).mean()*6+(yw**2).mean()*6; l['上体']=(relu(tr-15*D)**2+relu(0*D-tr)**2).mean()*20
    R=c['Rw'][:,ix['head']]; l['頭を揺らさない']=(((R[1:]-R[:-1])/dt)**2).sum((1,2)).mean()*.02
    hp=lambda s:pw[:,ix['hp'+s],1]-pw[:,ix['kn'+s],1]   # 股関節からひざまでの下がり（小さいほど、ひざが高い）
    KN=.155; l['ふり上げるひざ']=((win(t,-.20,-.10,.02)*(hp(O)-KN)**2).mean()*300)
    if G==O: l['おくれて上げるひざ']=((win(t,.10,.22,.02)*(hp(H)-KN)**2).mean()+(win(t,-.12,-.03,.015)*(hp(O)-KN)**2).mean())*900+(win(t,.16,.265,.015)*relu(.185-pw[:,ix['an'+H],1])**2).mean()*900+(win(t,-.30,.40,.02)*sum(relu(KN-hp(k))**2 for k in 'LR')).mean()*900   # 2つのひざは同じ高さまで
    else: l['かかとを引きつける']=(win(t,-.10,.04,.02)*relu(70*D-Q[:,col('kn'+H)])**2).mean()*3
    l['やわらかく着地']=(relu(fn.sum(1)-2.9)**2).mean()*3; lk=win(t,.17,.40,.02); l['着地でつぶれない']=(lk*relu(Q[:,col('kn'+G)]-58*D)**2).mean()*8
    a=0
    for s in 'LR': a=a+(relu(Q[:,col('el'+s)]-116*D)**2).mean()*4+(relu(pw[:,ix['sh'+s],0].abs()+.035-pw[:,ix['el'+s],0].abs())**2).mean()*60
    l['腕']=a; return l
def _cross(H,G,end):
    """H 踏み切る足、G 着地する足"""
    O='L' if H=='R' else 'R'; X='L' if G=='R' else 'R'; s0=-1.49
    st=[(O,-9,-.86,s0),(H,-9,-1.52,s0),(H,-1.22,-.84,-1.13),(O,-.83,-.45,-.76),(H,-.435,-.235,-.37),(G,.165,.44,.40),(X,.42,.80,.84),(G,.79,1.17,1.40),(X,1.16,1.54,1.97),(G,1.53,9,2.54)]; st=sorted([(a,b,min(c_,9.),d) for a,b,c_,d in st if b<end-.05],key=lambda k:k[1])
    def leg(s,hp,kn,an,to=0): return {'hpF'+s:hp,'kn'+s:kn,'an'+s:an,'to'+s:to}
    con=lambda s:leg(s,28,18,-2); mid=lambda s:leg(s,12,30,-14); off=lambda s:leg(s,-14,16,20,18); ear=lambda s:leg(s,0,58,15); swi=lambda s:leg(s,30,66,2); lat=lambda s:leg(s,36,34,0)
    arm=lambda fwd,a=22:dict([('shF'+fwd,a),('shF'+('L' if fwd=='R' else 'R'),-a-4),('el'+fwd,104),('el'+('L' if fwd=='R' else 'R'),88)])
    P=[(-1.95,dict(LR(hpF=0,kn=3,an=0,to=0,shF=0,shA=7,el=16,fr=75,hpA=1),spine=1)),(-1.66,dict(LR(hpF=5,kn=10,an=-6,shF=2,el=22),spine=2)),(-1.38,dict(**swi(H),**mid(O),**arm(O,10)))]; HO=dict(LR(shA=9,fr=80),spine=2)
    seq=[(H,O,-1.22,-.83),(O,H,-.83,-.435)]; Y=[(.42,X,G,.79),(.79,G,X,1.16),(1.16,X,G,1.53),(1.53,G,X,1.90)]
    def run(a,b,s,o): w=b-a; return [(a,dict(HO,**con(s),**ear(o),**arm(o,16))),(a+w*.35,dict(mid(s),**swi(o),**arm(o,3))),(a+w*.85,dict(off(s),**lat(o),**arm(s,20)))]
    for s,o,a,b in seq: P+=run(a,b,s,o)
    P+=[(-.435,dict(con(H),**ear(O),**arm(O,14))),(-.335,dict(leg(H,8,36,-16),**leg(O,38,80,0))),(-.235,dict(leg(H,-14,6,36,24),**leg(O,74,88,4),shFL=32,shFR=32,elL=98,elR=98))]
    if G==H: P+=[(-.05,dict(leg(H,8,84,24),**leg(O,70,84,8))),(.10,dict(leg(H,34,40,10),**leg(O,50,66,8))),(.165,dict(leg(H,30,20,8),**leg(O,44,64,6)))]
    else: P+=[(-.05,dict(leg(H,20,84,22),**leg(O,66,70,10))),(.10,dict(leg(H,62,84,10),**leg(O,38,32,12))),(.165,dict(leg(H,74,88,6),**leg(O,28,18,10)))]
    P+=[(.27,dict(leg(G,24,40,-14),**leg(X,50 if G==H else 66,72,2),**arm(G,10)))]
    for a,s,o,b in Y:
        if a<end: P+=run(a,b,s,o)
    P=[k for k in P if k[0]<end]+[(end,{})]; P[-1]=(end,P[-2][1])
    ts=np.r_[-1.95,-1.6,np.arange(-1.4,end,.2),end]; yy=lambda t:.669 if t<-1.5 else .72 if -.3<t<-.2 else .86 if -.1<t<.05 else .66
    return dict(name='大なわ：入って跳んで抜ける'+('（同じ足で着地）' if G==H else '（反対の足で着地）'),dur=1.95+end,t0=1.95,free=1,even=0,fps=75,knot=.045,wf=3.,asm=.015,tq=.03,smooth=.5,smb=.3,goal=cross_goal,legs=(H,G),steps=st,keep=.03,
      cols=['spine','spine2','chest','neck','head','spineY','spine2Y','chestY','neckY','spineZ','spine2Z']+[a+s for s in 'LR' for a in('shF','shA','shR','el','fr','wr','hpF','hpA','hpR','kn','an','to')],gw=dict(fr=.5,wr=.5,to=.3,an=.4,shR=.7),
      pose=P,pos=[(float(t),[0,yy(t),float(nawa_z(t))]) for t in ts],ori=[(-1.95,[0,0,0]),(-1.6,[3,0,0]),(-1.2,[8,0,0]),(-.5,[6,0,0]),(0,[4,0,0]),(end,[8,0,0])],hand=[(-1.95,.42,4,0,0),(-1.4,.5,3,0,0),(end,.5,3,0,0)])
TASKS['onawa_same']=_cross('R','R',1.80); TASKS['onawa_alt']=_cross('R','L',.95)
# 回し手。向き合う相手が +Z。縄を持つ右手（−X 側）が円をかく。dir＋1／−1＝向かい合う2人で回る向きが左右逆になる
def turner_hand(t,d,P=1.2): a=2*np.pi*np.asarray(t)/P; return np.stack([-.076+d*.229*np.sin(a),.821-.229*np.cos(a),.306+0*a],-1)
def turner_ext(d):
    def f(t):   # 縄が手を引く力（仮定）：相手の方へ 8N、回っている縄の方へ 7N
        a=2*np.pi*np.asarray(t)/1.2; return np.stack([d*7*np.sin(a),-7*np.cos(a),8+0*a],-1),turner_hand(t,d)
    return f
def turner_goal(c):
    """大なわの回し手：足を前後に開いて立ち、ひざと体重の移動で大きく回す"""
    t,D,Q,S,pw,Rw,h,fn,f,C=c['tm'],c['D'],c['Q'],c['S'],c['pw'],c['Rw'],c['h'],c['fn'],c['foot'],c['c']; ix=c['B'].ix; col=c['cols'].index; nm=c['names']; l={}; d=c['task']['dir']; sd=lambda s:f&torch.tensor([n.endswith(s) for n in nm])
    l['足だけ']=fn[:,~f].sum(1).mean()*5; l['足をつく']=sum((relu(h[:,sd(s)].min(1).values-.002)**2).mean() for s in 'LR')*5e3
    l['足の場所']=sum(((pw[:,ix['to'+s],2]-z)**2+(pw[:,ix['to'+s],0]-x)**2).mean() for s,x,z in(('R',-.125,.20),('L',.125,-.03)))*400
    w=ix['wrR']; y,z=-Rw[:,w,:,1],Rw[:,w,:,2]; p=pw[:,w]+y*.045+z*.0145; T_=torch.tensor(turner_hand(t.numpy(),d),dtype=torch.float32); l['手の円']=((p-T_)**2).sum(1).mean()*600
    l['ひじは下']=relu(pw[:,ix['elR'],1]-pw[:,ix['shR'],1]+.06).pow(2).mean()*60+relu(pw[:,ix['elR'],0]+.13).pow(2).mean()*80
    tr=S[:,3]+sum(Q[:,col(k)] for k in('spine','spine2','chest')); yw=S[:,4]+sum(Q[:,col(k)] for k in('spineY','spine2Y','chestY'))
    l['顔は相手']=((tr+Q[:,col('neck')]+Q[:,col('head')]-3*D)**2).mean()*6+((yw+Q[:,col('neckY')])**2).mean()*8; l['上体']=(relu(tr-12*D)**2+relu(-4*D-tr)**2).mean()*10
    a=2*np.pi*t/1.2; l['体で回す']=((yw-(-d)*9*D*torch.sin(a))**2).mean()*3+((C[:,0]-C[:,0].mean()-d*.022*torch.sin(a))**2).mean()*300+((C[:,1]-C[:,1].mean()+.020*torch.cos(a))**2).mean()*300
    l['ひざ']=sum((relu(10*D-Q[:,col('kn'+s)])**2+relu(Q[:,col('kn'+s)]-34*D)**2).mean() for s in 'LR')*6; return l
for k_,d_ in(('mawasu_a',1),('mawasu_b',-1)):
    TASKS[k_]=dict(name='大なわ：回し手',dur=1.2,cyc=1,even=1,rep=3,fps=60,knot=.075,wf=3.,asm=.02,tq=.04,smooth=.6,goal=turner_goal,dir=d_,ext=turner_ext(d_),keep=.02,
      cols=['spine','spine2','chest','neck','head','spineY','spine2Y','chestY','neckY','spineZ','spine2Z']+[a+s for s in 'LR' for a in('shF','shA','shR','el','fr','wr','hpF','hpA','hpR','kn','an','to')],gw=dict(shFR=.05,fr=.4,wr=1.,to=.5),
      pose=[(0,dict(LR(hpF=12,kn=22,an=-10,hpA=5,shF=4,shA=10,el=18,fr=80),hpFR=20,shFR=25,elR=28,spine=2)),(.6,dict(hpFR=17,knL=14,knR=14,shFR=38,elR=104)),(1.2,dict(LR(hpF=12,kn=22),hpFR=20,shFR=25,elR=28))],
      pos=[(0,[0,.64,.06]),(.6,[0,.655,.06]),(1.2,[0,.64,.06])],ori=[(0,[3,0,0]),(1.2,[3,0,0])],hand=[(0,.45,4,0,0),(1.2,.45,4,0,0)],handR=[(0,.97,0,0,0),(1.2,.97,0,0,0)])
