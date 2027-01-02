// 比較ページ用の動きのデータを作る。子どもの人形＝tools/child/solve.py が力学から解いた動き（models/child9/solved/*.json）、
// 今の人形＝公開中のページ（app/src/*.html）の技をそのまま書き出したもの（比べるための対照。正しい動きの見本ではない）。
// 使い方: node tools/child/bake.js [three.min.js のパス]  → models/child9/motions.js
const {chromium}=require('playwright'), fs=require('fs'), path=require('path');
const R=path.resolve(__dirname,'../..'), three=process.argv[2];
const CLIPS=[{id:'zenten',page:'roll',tech:'zenten',name:'前転',floor:.04},{id:'koten',name:'後転'},{id:'sokuten',page:'cartwheel',name:'側転',floor:.016},{id:'jump',name:'その場ジャンプ'},{id:'nawa',page:'jumprope',tech:'mae',name:'縄跳び（前とび）',floor:0,dur:2.88},{id:'kakeashi',page:'jumprope',tech:'kake',name:'駆け足跳び',floor:0,dur:3.36},{id:'nijuu',page:'jumprope',tech:'niju',name:'二重跳び',floor:0,dur:3.1},{id:'sanjuu',name:'三重跳び'},{id:'kaikyaku',page:'vault',tech:'kaikyaku',name:'開脚跳び',floor:0},{id:'kakaekomi',page:'vault',tech:'kakaekomi',name:'かかえ込み跳び',floor:0},{id:'daijou',page:'vault',tech:'daijou',name:'台上前転',floor:0}];
const rd=f=>fs.readFileSync(path.join(R,f),'utf8');
const pageOf=name=>rd(`app/src/${name}.html`).replace(/^\s*\/\/@include\s+(\S+)/gm,(m,f)=>rd(f)).replace(/=\s*buildMannequin\(THREE,\s*css\)/,()=>'=window.__fig=buildMannequin(THREE,css)');
const enc=(a,k)=>Buffer.from(new Int16Array(a.map(x=>Math.round(x*k))).buffer).toString('base64');
function solved(id){ const c=JSON.parse(rd(`models/child9/solved/${id}.json`)), ps=c.p.every(v=>Math.abs(v)<3.99)?8192:4096; /* 位置の刻み：±4m に収まらない技（助走つき）は粗くして±8m まで */ if(!c.p.every(v=>Math.abs(v)*ps<32767)) throw Error(id+'：位置が表せる範囲を超えた'); return {n:c.n,dur:c.dur,fps:c.fps,floor:0,names:c.names,q:enc(c.q,32767),p:enc(c.p,ps),ps,cop:c.cop,F:c.F,scene:c.scene,rope:c.rope}; }
(async()=>{ const opt={args:['--use-gl=swiftshader','--enable-unsafe-swiftshader']}; if(process.env.CHROME) opt.executablePath=process.env.CHROME;
  const b=await chromium.launch(opt), out={fps:30,clips:{}};
  const waitIdle=p=>p.waitForFunction(()=>{ const e=document.getElementById('busy'); return !e||e.style.display==='none'||e.style.display===''; },null,{timeout:30000});
  const one=async c=>{ const p=await b.newPage(); p.on('pageerror',e=>console.log('ページのエラー',c.id,e.message)); if(three) await p.route('**/three.min.js',r=>r.fulfill({path:path.resolve(three),contentType:'text/javascript'}));
    const f=path.join(require('os').tmpdir(),`bake_${process.pid}_${c.id}.html`); fs.writeFileSync(f,pageOf(c.page)); await p.goto('file://'+f); await p.waitForFunction(()=>window.__motion); await waitIdle(p);
    if(c.tech){ await p.evaluate(t=>{ const M=window.__motion; if(M.useTech) M.useTech(t); else if(typeof M.tech==='function') M.tech(t); },c.tech); await p.waitForTimeout(200); await waitIdle(p); }
    const r=await p.evaluate(c=>{ const M=window.__motion, G=window.__fig, D=Math.PI/180, V=()=>new THREE.Vector3(), fps=30, dur=c.dur||M.DUR, N=Math.round(dur*fps)+1;
      const J={}; Object.keys(M.J).forEach(n=>J[n]=M.J[n]); ['R','L'].forEach(s=>{ const F=G.fingers[s]; J['f0a'+s]=F.thumb.tb; J['f0b'+s]=F.thumb.tj; F.forEach((f,i)=>{J[`f${i+1}a${s}`]=f.base;J[`f${i+1}b${s}`]=f.j2;}); });
      const names=Object.keys(J), body=J.pelvis.parent, floor=c.floor, S=[];
      for(let i=0;i<N;i++){ M.setPose(Math.min(dur,i/fps)); body.updateMatrixWorld(true); const p=V(),q=new THREE.Quaternion(),s=V(); body.matrixWorld.decompose(p,q,s); S.push({p,q,pel:J.pelvis.position.clone(),r:names.map(n=>J[n].quaternion.clone())}); }
      const e=(arr,k)=>{ const a=new Int16Array(arr.map(x=>Math.round(x*k))); let s=''; new Uint8Array(a.buffer).forEach(x=>s+=String.fromCharCode(x)); return btoa(s); };
      const Q=[]; S.forEach((s,i)=>s.r.concat([s.q]).forEach((q,j)=>{ const pq=i?(S[i-1].r.concat([S[i-1].q]))[j]:null; if(pq&&q.dot(pq)<0) q.set(-q.x,-q.y,-q.z,-q.w); Q.push(q.x,q.y,q.z,q.w); }));
      return {n:N,dur,fps,floor,names,q:e(Q,32767),p:e(S.flatMap(s=>[s.p.x,s.p.y,s.p.z]),8192)}; },c); await p.close(); fs.unlinkSync(f); return r; };
  const now=await Promise.all(CLIPS.map(c=>c.page?one(c):null)); CLIPS.forEach((c,i)=>{ out.clips[c.id]={name:c.name,now:now[i],child:solved(c.id)}; });
  fs.writeFileSync(path.join(R,'models/child9/motions.js'),'// 生成物：tools/child/bake.js で作る。直接直さない\nwindow.CHILD9_MOTION='+JSON.stringify(out)+';\n'); await b.close(); })();
