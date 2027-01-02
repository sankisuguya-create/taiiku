// 節目：名前・人形の時刻・見る所。手をつく＝先の手が床に着いた時、足がつく＝先の足が床に着いた時（人形の手首・足首の高さから決めた）
const MOM=[['かまえ',0,'立ちかた'],['手をつく',.80,'手を つくところ'],['さかさま',1.20,'足の ひらきかた'],['足がつく',1.65,'足が おりるところ'],['立つ',2.15,'さいごの むき']], D=Math.PI/180;
const pd=$('pd'), pv=$('pv'), v=$('v');
const renderer=new THREE.WebGLRenderer({antialias:true}); renderer.setPixelRatio(Math.min(devicePixelRatio||1,1.5)); pd.appendChild(renderer.domElement);
const scene=new THREE.Scene(); scene.background=new THREE.Color(css('--stage')); scene.add(new THREE.HemisphereLight(0xffffff,0x8899aa,.75)); const sun=new THREE.DirectionalLight(0xffffff,.6); sun.position.set(2,4,3); scene.add(sun);
const cam=new THREE.PerspectiveCamera(24,1,.1,50), world=new THREE.Group(); scene.add(world);
const MQ=buildChild(THREE,css,{kind:'gym'}), J=MQ.J_; world.add(MQ.root);
const plane=(w,h,c,y)=>{ const m=new THREE.Mesh(new THREE.PlaneGeometry(w,h),new THREE.MeshBasicMaterial({color:c})); m.rotation.x=-Math.PI/2; m.position.set(1.25,y,0); scene.add(m); return m; };
plane(14,8,0xe9d9bd,0); plane(3.8,1,0x6f9fd0,.012); plane(3.6,.03,0xffffff,.02);
const clips=childClips(THREE,MQ,window.CHILD9_CLIPS,{at:[.35,.02,-.1]}); clips.use('sokuten');
// 左右を入れかえて映す時も、赤いバンドは見た目の右手・右足に付ける
const bandG=[]; MQ.root.traverse(o=>{ const c=o.isSkinnedMesh&&o.geometry.attributes.color; if(!c) return; const r=new THREE.Color('#D32F1E'), b=new THREE.Color('#1A5FD0'), q=[...c.array], n=q.length/3, is=(i,k)=>Math.abs(q[i*3]-k.r)+Math.abs(q[i*3+1]-k.g)+Math.abs(q[i*3+2]-k.b)<.02;
  const at=[]; for(let i=0;i<n;i++) if(is(i,r)) at.push([i,b,r]); else if(is(i,b)) at.push([i,r,b]); if(at.length===n) bandG.push([c,at]); });
// 合わせる値：mirror 左右を入れかえる・az 見る向き・z 両方の引き・s/x/y 動画の大きさと位置（人形の体の長さ＝1に対する）・T 節目の動画の時刻
const S={mirror:false,az:0,zoom:1,s:1,x:0,y:0,T:[0,1,2,3,4],auto:false}; let W=0,H=0,cur=0,playing=false,slow=true,dirty=true,url=null,ref=null,job=0;
function setMirror(m){ S.mirror=m; world.scale.x=m?-1:1; world.position.x=m?2.5:0; bandG.forEach(([c,at])=>{ at.forEach(([i,a,b])=>{ const k=m?a:b; c.setXYZ(i,k.r,k.g,k.b); }); c.needsUpdate=true; }); scene.updateMatrixWorld(true); }
function setCam(){ const d=7.4*S.zoom*Math.max(1,1.15/(W/H||1)), e=.07; cam.aspect=W/H||1; cam.position.set(1.25+Math.sin(S.az)*Math.cos(e)*d,.95+Math.sin(e)*d,Math.cos(S.az)*Math.cos(e)*d); cam.lookAt(1.25,.95,0); cam.updateProjectionMatrix(); cam.updateMatrixWorld(true); }
function dollAt(t){ clips.pose(t); scene.updateMatrixWorld(true); const p={}, w=new THREE.Vector3(); for(const n in VF_ID){ const o=J[n.slice(0,2)+(S.mirror?(n[2]==='L'?'R':'L'):n[2])]; o.getWorldPosition(w).project(cam); p[n]={x:(w.x+1)/2*W,y:(1-w.y)/2*H}; } return vfMeasure(p); }
const keep=fn=>{ const o=[S.mirror,S.az]; setMirror(false); S.az=0; setCam(); const r=fn(); setMirror(o[0]); S.az=o[1]; setCam(); return r; };
// 人形の節目での体の傾き（回る向きを正にそろえる）
const DOLL=(()=>{ W=600; H=450; return keep(()=>{ const F=[]; for(let i=0;i<=43;i++) F.push(Object.assign(dollAt(i*.05),{t:i*.05})); const u=vfUnwrap(F), dir=Math.sign(u.find(f=>Math.abs(f.a)>135).a), at=t=>u[Math.round(t/.05)].a*dir; return {dir,front:F[0].front>0,lv:[1,2,3].map(i=>at(MOM[i][1])),ratio:F[43].len/F[0].len}; }); })();
function place(){ ref=ref||{len:v.videoHeight*.5,x:v.videoWidth/2,y:v.videoHeight*.85}; const m=dollAt(0), k=m.len/ref.len*S.s, gx=m.an.x+S.x*m.len, gy=m.ground+S.y*m.len; v.style.width=v.videoWidth+'px'; v.style.height=v.videoHeight+'px'; v.style.transform=`translate(${gx-ref.x*k}px,${gy-ref.y*k}px) scale(${k})`; $('foot').style.top=gy+'px'; }
function layout(){ W=pd.clientWidth; H=pd.clientHeight; if(!W) return; renderer.setSize(W,H); setCam(); if(v.videoWidth) place(); dirty=true; }
new ResizeObserver(layout).observe(pd);
const toDoll=t=>{ const T=S.T; if(t<=T[0]) return 0; for(let i=1;i<5;i++) if(t<=T[i]) return MOM[i-1][1]+(MOM[i][1]-MOM[i-1][1])*(t-T[i-1])/(T[i]-T[i-1]); return 2.15; };
const span=()=>[Math.max(0,S.T[0]-.3),Math.min(v.duration||1,S.T[4]+.4)];
// 画面の部品
const mb=MOM.map(([n],i)=>{ const b=document.createElement('button'); b.textContent=n; b.onclick=()=>moment(i); $('ms').appendChild(b); return b; });
const hint=t=>{ $('hint').textContent=t; };
function mark(){ mb.forEach((b,i)=>b.setAttribute('aria-pressed',String(i===cur))); $('bk').disabled=$('fw').disabled=cur<0; }
function moment(i){ stop(); cur=i; v.currentTime=S.T[i]; mark(); hint($('fix').hidden?'「'+MOM[i][2]+'」を くらべよう。ちがうところは どこかな':'人形と 同じところに なるように、動画を ◀ ▶ で うごかそう'); dirty=true; }
function stop(){ playing=false; v.pause(); $('play').textContent='▶ ながす'; }
$('play').onclick=()=>{ if(playing) return stop(); const [a,b]=span(); if(v.currentTime>=b-.05||v.currentTime<a) v.currentTime=a; cur=-1; mark(); hint(''); playing=true; v.playbackRate=slow?.25:1; v.play().catch(stop); $('play').textContent='❚❚ とめる'; };
$('slow').onclick=()=>{ slow=!slow; $('slow').setAttribute('aria-pressed',String(slow)); v.playbackRate=slow?.25:1; };
$('seek').oninput=()=>{ stop(); cur=-1; mark(); hint(''); const [a,b]=span(); v.currentTime=a+(b-a)*$('seek').value/1000; dirty=true; };
v.addEventListener('seeked',()=>dirty=true);
function fixOpen(o){ $('fix').hidden=!o; $('foot').hidden=!o; $('fixB').setAttribute('aria-expanded',String(o)); $('fixB').innerHTML=o?'なおした':'ずれを なおす'; if(o&&cur<0) moment(1); else if(cur>=0) moment(cur); }
$('fixB').onclick=()=>fixOpen($('fix').hidden);
// 動画だけを前後に動かし、その節目の時刻として覚える。押し続けると続けて動く
function nudge(d){ if(cur<0) return; const lo=cur?S.T[cur-1]+.03:0, hi=cur<4?S.T[cur+1]-.03:v.duration-.03; S.T[cur]=clamp(S.T[cur]+d,lo,Math.max(lo,hi)); v.currentTime=S.T[cur]; dirty=true; }
function shift(d){ if(cur===0&&!S.auto){ S.T=S.T.map(t=>clamp(t+d,0,v.duration)); v.currentTime=S.T[0]; dirty=true; } else nudge(d); }   // 自動で合わなかった時、「かまえ」を動かすと全部の節目が一緒に動く
function hold(b,fn){ let h=0; const end=()=>{ clearTimeout(h); clearInterval(h); }; b.addEventListener('pointerdown',()=>{ fn(1); h=setTimeout(()=>{ h=setInterval(()=>fn(3),100); },450); }); ['pointerup','pointerleave','pointercancel'].forEach(e=>b.addEventListener(e,end)); b.addEventListener('keydown',e=>{ if(e.key==='Enter'||e.key===' ') fn(1); }); }
hold($('bk'),n=>shift(-n/30)); hold($('fw'),n=>shift(n/30)); const size=k=>n=>{ S.s=clamp(S.s*Math.pow(k,n),.2,6); place(); }; hold($('big'),size(1.02)); hold($('sml'),size(1/1.02));
const turn=d=>n=>{ S.az+=d*n*5*D; setCam(); place(); dirty=true; }; hold($('tl'),turn(-1)); hold($('tr'),turn(1)); $('flip').onclick=()=>{ setMirror(!S.mirror); setCam(); place(); dirty=true; };
let drag=null; pv.addEventListener('pointerdown',e=>{ if($('fix').hidden) return; drag=[e.clientX,e.clientY]; pv.setPointerCapture(e.pointerId); }); pv.addEventListener('pointermove',e=>{ if(!drag) return; const L=dollAt(0).len; S.x+=(e.clientX-drag[0])/L; S.y+=(e.clientY-drag[1])/L; drag=[e.clientX,e.clientY]; place(); dirty=true; }); ['pointerup','pointercancel'].forEach(n=>pv.addEventListener(n,()=>drag=null));
$('other').onclick=()=>{ stop(); $('main').hidden=true; $('start').hidden=false; $('say').textContent=''; $('file').value=''; };
// 読み取った結果で合わせる
function fit(r){ const f=r.fit; Object.assign(S,{zoom:1,s:1,x:0,y:0,az:0,auto:!!f}); setMirror(false); ref=null;
  if(!f){ const a=Math.max(0,Math.min(1,v.duration*.2)); S.T=MOM.map(m=>Math.min(v.duration,a+m[1])); return; }
  S.T=f.times; ref=f.start; const back=(f.start.front>0)!==DOLL.front, dir=DOLL.dir*(back?-1:1); setMirror(dir!==f.dir); const y=vfYaw(f,v.videoWidth,v.videoHeight,DOLL.ratio); S.yaw=y; const sx=f.dir;   // y＞0：進むほど奥へ
  S.az=(back?Math.PI:0)-(y||0)*D*sx;
  setCam(); const m=dollAt(0), k=m.len/ref.len, xs=f.F.map(p=>m.an.x+(p.hp.x-ref.x)*k), far=Math.max(...xs.map(x=>Math.abs(x-W/2)))+m.len*.45; if(far>W/2) S.zoom=Math.min(1.8,far/(W/2)); }   // 動画の体がはみ出す時は、両方を同じだけ引く
async function open(file){ const my=++job; stop(); if(url) URL.revokeObjectURL(url); url=URL.createObjectURL(file); const say=h=>{ $('say').innerHTML=h; }, bad=new Promise((_,ng)=>{ v.onerror=()=>ng(new Error('video')); });
  say('動画を よんでいます<span class="ldots" aria-hidden="true"></span>'); $('file').disabled=true; let r={};
  try{ v.src=url; v.play().then(()=>v.pause()).catch(()=>{}); await Promise.race([bad,new Promise(ok=>{ v.onloadeddata=ok; }),new Promise((_,ng)=>setTimeout(()=>ng(new Error('video')),15000))]); if(!v.videoWidth) throw new Error('video');
    try{ r=await vfAnalyze(v,DOLL.lv,p=>say('うごきを しらべています '+Math.round(p*100)+'%')); }catch(e){ console.warn('読み取れません',e); r={err:String(e&&e.message||e)}; }
    if(my!==job) return; window.__cmp={r,S,DOLL,dollAt,moment,toDoll}; $('start').hidden=true; $('main').hidden=false; W=pd.clientWidth; H=pd.clientHeight; fit(r); layout(); cur=1; $('fix').hidden=true; $('foot').hidden=true; if(r.fit){ fixOpen(false); moment(1); } else { cur=0; fixOpen(true); hint('じどうで 合わせられませんでした。「かまえ」から じゅんに、動画を ◀ ▶ で 合わせよう'); }
  }catch(e){ say('この動画は ひらけません。この端末の カメラで とった動画を えらんでください。'); } finally { $('file').disabled=false; } }
$('file').onchange=()=>{ const f=$('file').files[0]; if(f) open(f); };
function frame(){ if(W&&!$('main').hidden){ const t=v.currentTime, [a,b]=span(); if(playing){ dirty=true; if(t>=b||v.ended) stop(); } if(dirty){ dirty=false; clips.pose(cur>=0&&!playing?MOM[cur][1]:toDoll(t)); renderer.render(scene,cam); if(document.activeElement!==$('seek')||playing) $('seek').value=Math.round((t-a)/(b-a)*1000); } } requestAnimationFrame(frame); }
window.__doll={scene,renderer,clips,setMirror}; // 検査用（tools/verify/videofit.js）
requestAnimationFrame(frame);
