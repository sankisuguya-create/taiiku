// 児童の動画を人形と並べるための読み取り。動画は端末の中だけで読む（外へ送らない）。使うページ：prototypes/sokuten-compare
// 姿勢を読む部品：MediaPipe Pose Landmarker（Apache-2.0）。逆さの人は読みにくいので、直前の体の傾きに合わせて絵を回してから読む
const VF_LIB='https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14', VF_MODEL='https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task';
async function vfReader(){
  const V=await import(VF_LIB+'/vision_bundle.mjs'), fs=await V.FilesetResolver.forVisionTasks(VF_LIB+'/wasm');
  return V.PoseLandmarker.createFromOptions(fs,{baseOptions:{modelAssetPath:VF_MODEL,delegate:'CPU'},runningMode:'IMAGE',numPoses:1,minPoseDetectionConfidence:.4,minPosePresenceConfidence:.4});
}
// 体の測り方（動画も人形も同じ）。点は画面の向き（y は下向き）。ang：腰→肩の向き。0＝まっすぐ立つ、90＝右へ倒れる、180＝逆さ
function vfMeasure(p){ const mid=(a,b)=>({x:(a.x+b.x)/2,y:(a.y+b.y)/2}), d=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y), sh=mid(p.shL,p.shR), hp=mid(p.hpL,p.hpR), an=mid(p.anL,p.anR);
  return {sh,hp,an,ang:Math.atan2(sh.x-hp.x,hp.y-sh.y)*180/Math.PI,len:d(sh,hp)+(d(p.hpL,p.anL)+d(p.hpR,p.anR))/2,ground:Math.max(p.anL.y,p.anR.y),front:p.shL.x-p.shR.x}; }
const VF_ID={shL:11,shR:12,hpL:23,hpR:24,anL:27,anR:28};
// カメラは止まっているので、明るさが変わった所＝人が動いた範囲。そこだけを切り出して読む（遠くて小さい人も読める）
async function vfBox(v,end){ const W=v.videoWidth, H=v.videoHeight, w=160, h=Math.max(1,Math.round(H*w/W)), c=document.createElement('canvas'); c.width=w; c.height=h; const g=c.getContext('2d',{willReadFrequently:true}), lo=new Uint8Array(w*h).fill(255), hi=new Uint8Array(w*h);
  for(let i=0;i<14;i++){ await vfSeek(v,.02+(end-.04)*i/13); g.drawImage(v,0,0,w,h); const d=g.getImageData(0,0,w,h).data; for(let j=0;j<w*h;j++){ const l=(d[j*4]*3+d[j*4+1]*6+d[j*4+2])/10; if(l<lo[j]) lo[j]=l; if(l>hi[j]) hi[j]=l; } }
  const X=new Array(w).fill(0), Y=new Array(h).fill(0); for(let j=0;j<w*h;j++) if(hi[j]-lo[j]>36){ X[j%w]++; Y[j/w|0]++; } const a=A=>A.findIndex(n=>n>1), b=A=>A.length-[...A].reverse().findIndex(n=>n>1); const full={x:W/2,y:H/2,n:Math.max(W,H)}; if(a(X)<0||a(Y)<0) return full;
  const r=W/w, x0=a(X)*r,x1=b(X)*r,y0=a(Y)*r,y1=b(Y)*r, n=Math.max(x1-x0,y1-y0)*1.25; return n<Math.max(W,H)*.12?full:{x:(x0+x1)/2,y:(y0+y1)/2,n:Math.min(n,full.n)}; }
// 動画の時刻 t の1枚を読む。hint：直前の傾き。読めなければ null
async function vfSeek(v,t){ if(Math.abs(v.currentTime-t)<1e-4&&v.readyState>1) return; await new Promise((ok,ng)=>{ const tm=setTimeout(()=>ng(new Error('seek')),6000); v.addEventListener('seeked',()=>{ clearTimeout(tm); ok(); },{once:true}); v.currentTime=t; }); }
function vfRead(R,v,cv,hint,box){ const N=cv.width, k=N/box.n, g=cv.getContext('2d',{willReadFrequently:true}), q0=((Math.round(hint/90)%4)+4)%4; let best=null;
  for(const q of [...new Set([q0,0,2,1,3])]){ const a=-q*Math.PI/2, c=Math.cos(a), s=Math.sin(a); g.setTransform(1,0,0,1,0,0); g.fillStyle='#888'; g.fillRect(0,0,N,N); g.translate(N/2,N/2); g.rotate(a); g.scale(k,k); g.drawImage(v,-box.x,-box.y);
    const r=R.detect(cv).landmarks[0]; if(!r) continue; const p={}; let vis=1;
    for(const n in VF_ID){ const l=r[VF_ID[n]], x=(l.x-.5)*N, y=(l.y-.5)*N; vis=Math.min(vis,l.visibility==null?1:l.visibility); p[n]={x:(x*c+y*s)/k+box.x,y:(-x*s+y*c)/k+box.y}; }   // 回した分をもどして動画の画素に
    const m=Object.assign(vfMeasure(p),{vis}); if(!best||vis>best.vis) best=m; if(vis>.5) break; }
  return best&&best.vis>.3?best:null; }
// 傾きを続いた角度にする（人形用。読み違いが無い時）
function vfUnwrap(F){ let a=0,last=null; return F.map(f=>{ if(last==null) a=f.ang; else a+=((f.ang-last+540)%360)-180; last=f.ang; return Object.assign({},f,{a}); }); }
// 動画用：側転の傾きは0度から360度へ一方向に進む。左右どちらへ回ったか（dir）と、逆さになった所（c）を、いちばん合うように選び、読み違いは前後でならす
function vfTurn(raw){ const F=raw.filter(Boolean); let best=null; for(const dir of [1,-1]) for(let c=1;c<F.length-1;c++){ const u=((F[c].ang*dir)%360+360)%360; if(Math.abs(u-180)>50) continue;
    const y=F.map((f,i)=>{ let a=((f.ang*dir)%360+360)%360; if(i<c&&a>270) a-=360; if(i>=c&&a<90) a+=360; return a; }), B=[];
    y.forEach((a,i)=>{ let b={s:a*F[i].vis,w:F[i].vis,n:1}; while(B.length&&B[B.length-1].s/B[B.length-1].w>=b.s/b.w){ const p=B.pop(); b={s:b.s+p.s,w:b.w+p.w,n:b.n+p.n}; } B.push(b); });
    const z=B.flatMap(b=>new Array(b.n).fill(b.s/b.w)), e=z.reduce((t,q,i)=>t+Math.min(90,Math.abs(q-y[i]))*F[i].vis,0)/F.length; if(!best||e<best.e) best={e,dir,z}; }
  return best&&{dir:best.dir,err:best.e,F:F.map((f,i)=>Object.assign({},f,{a:best.z[i]}))}; }
const vfCross=(F,lv,from)=>{ for(let i=Math.max(1,from||0);i<F.length;i++) if(F[i-1].a<lv&&F[i].a>=lv) return {i,t:F[i-1].t+(F[i].t-F[i-1].t)*(lv-F[i-1].a)/(F[i].a-F[i-1].a)}; return null; };
// 側転の節目の時刻を探す。lv：人形の節目（手をつく・さかさま・足がつく）での体の傾き。戻り値 {times:[構え,手,逆さ,足,立つ], dir, front, start, end} か null
function vfFind(raw,lv){ const q=vfTurn(raw); if(!q||q.F.length<8||q.err>25) return null; const {F,dir}=q, top=F[F.length-1].a; if(F[0].a>45||top<315) return null;
  const mid=vfCross(F,lv[1],0); if(!mid) return null; const hc=vfCross(F,lv[0],0), i=hc?hc.i:mid.i, hand=hc?hc.t:F[0].t, foot=vfCross(F,lv[2],mid.i), up=vfCross(F,Math.min(346,top-4),mid.i); if(!foot||!up) return null;
  const L=median(F.filter(f=>f.a<25||f.a>335).map(f=>f.len)); if(!L) return null;
  const mv=(k,w)=>{ let j=k; while(j>0&&F[k].t-F[j].t<w) j--; return (Math.hypot(F[k].hp.x-F[j].hp.x,F[k].hp.y-F[j].hp.y)+Math.hypot(F[k].an.x-F[j].an.x,F[k].an.y-F[j].an.y))/L+Math.abs(F[k].ang-F[j].ang)/60; };
  // 構え＝手をつく前で、0.24秒の間ほとんど動かなかった最後の所。止まっていない時は、手→足の速さから手前に取る
  const tempo=(foot.t-hand)/.85; let s=-1; for(let k=i-1;k>0&&F[k].t>hand-.8*tempo-1;k--) if(F[k].a<20&&F[k].t>=.24&&mv(k,.24)<.035){ s=k; break; }
  const still=s>=0; if(!still){ s=0; while(s<i-1&&F[s+1].t<=hand-.8*tempo) s++; } const e=Math.min(F.length-1,up.i);
  const near=(c)=>{ const q=F.filter(f=>Math.abs(f.t-F[c].t)<.28&&(f.a<25||f.a>335)), u=q.length?q:[F[c]]; return {len:median(u.map(f=>f.len)),x:median(u.map(f=>f.an.x)),y:median(u.map(f=>f.ground)),front:median(u.map(f=>f.front))}; };
  const end=F.findIndex((f,k)=>k>=e&&(k===F.length-1||mv(k,.16)<.04)), times=[F[s].t,hand,mid.t,foot.t,Math.max(up.t,F[e].t)]; for(let k=1;k<5;k++) if(times[k]<=times[k-1]) return null;
  return {times,dir,still,err:q.err,start:near(s),end:near(end<0?e:end),F}; }
// 進む向きが画面に対して何度ななめか（＋：奥へ）。始めと終わりの体の大きさの差から出す（r0：人形を真横から見た時の、終わり÷始めの大きさ）。レンズの広さは横65度と仮定（根拠は一般的な端末のカメラ。未確認）
function vfYaw(r,W,H,r0){ const f=Math.max(W,H)/2/Math.tan(32.5*Math.PI/180), z1=f/r.start.len, z2=f/r.end.len*r0, x1=(r.start.x-W/2)*z1/f, x2=(r.end.x-W/2)*z2/f, y=Math.atan2(z2-z1,Math.abs(x2-x1))*180/Math.PI; return Math.abs(y)<=40?y:null; }
const clamp01=x=>Math.max(0,Math.min(1,x)), median=a=>{ const b=[...a].sort((p,q)=>p-q); return b.length?b[b.length>>1]:0; };
// 動画を読んで節目を見つける。初めは0.25秒ごと、次に回っている前後だけ細かく
async function vfAnalyze(v,lv,say){ const T0=performance.now(), R=await vfReader(), T1=performance.now(), cv=document.createElement('canvas'); cv.width=cv.height=384; const all=new Map(); let n=0;
  const pass=async(a,b,dt,p0,p1)=>{ let h=0; for(let t=a;t<b;t+=dt){ let k=Math.round(t*1000); const near=[...all.keys()].find(q=>Math.abs(q-k)<35); if(near!=null) k=near; else { await vfSeek(v,t); const m=vfRead(R,v,cv,h,box); n++; all.set(k,m&&Object.assign(m,{t})); } const m=all.get(k); if(m) h=m.ang; say(p0+(p1-p0)*(t-a)/(b-a)); await new Promise(r=>setTimeout(r)); } };
  const list=()=>[...all.entries()].sort((a,b)=>a[0]-b[0]).map(e=>e[1]); const end=Math.min(v.duration-.05,20);
  const box=await vfBox(v,end);
  try{ await pass(.02,end,.25,0,.7); const q=vfTurn(list()), c=q&&q.F, i=c?c.findIndex(f=>f.a>150):-1; if(i<0) return {n,ms:performance.now()-T0,load:T1-T0,F:list()};
    await pass(Math.max(.02,c[i].t-1.6),Math.min(end,c[i].t+1.6),.08,.7,1); return Object.assign({n,ms:performance.now()-T0,load:T1-T0,box,F:list()},{fit:vfFind(list(),lv)}); } finally { R.close(); } }
