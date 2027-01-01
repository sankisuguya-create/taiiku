// 動きのページ（app/src/*.html）の技を、関節の角度のデータに書き出す。今の人形と子どもの人形の両方で。
// 動きは形の崩れを試すための仮の素材で、正しい動きの見本ではない（直す所が多い）。人形の可動域をこの動きに合わせて変えない。
// 使い方: node tools/child/bake.js [three.min.js のパス]  → models/child9/motions.js
// 子どもの人形だけ、書き出す時に (1) 転がる間は皮膚の一番低い点を床に合わせる (2) 床を突き抜ける手・足を、手首・足首を曲げて床の上に出す。
const {chromium}=require('playwright'), fs=require('fs'), path=require('path');
const R=path.resolve(__dirname,'../..'), three=process.argv[2];
const CLIPS=[{id:'zenten',page:'roll',tech:'zenten',name:'前転',floor:.04,roll:[0.66,1.42]},{id:'sokuten',page:'cartwheel',tech:null,name:'側転',floor:.016}];
const rd=f=>fs.readFileSync(path.join(R,f),'utf8');
function pageOf(name,kind){ return rd(`app/src/${name}.html`).replace(/^\s*\/\/@include\s+(\S+)/gm,(m,f)=>rd(f))
  .replace(/=\s*buildMannequin\(THREE,\s*css\)/,()=>kind==='now'?'=window.__fig=buildMannequin(THREE,css)':'=window.__fig=buildChild(THREE,css)')
  .replace(/\[J_\.(neck|chest|spine2|spine|pelvis),(0\.\d+)\]/g,(m,j,v)=>kind==='now'?m:`[J_.${j},MQ.rollR.${j}]`); }
// 前転の足の向き：元の式は骨盤の前向きを床へ落とすので、腰が頭より上がるとつま先が後ろを向く（app/src/roll.html にも同じ問題がある）。左右の軸から前を決めて避ける
const TOEFIX=h=>{ const a='const pf=v3(0,0,1).transformDirection(J_.pelvis.matrixWorld); pf.y=0;'; if(!h.includes(a)) throw new Error('足の向きの式が見つからない'); return h.replace(a,()=>'const pf=v3(1,0,0).transformDirection(J_.pelvis.matrixWorld).cross(v3(0,1,0)); pf.y=0;'); };
(async()=>{ const b=await chromium.launch({args:['--use-gl=swiftshader','--enable-unsafe-swiftshader']}), out={fps:30,clips:{}};
  const one=async(c,kind)=>{ const p=await b.newPage(); p.on('pageerror',e=>console.log('ページのエラー',c.id,kind,e.message)); if(three) await p.route('**/three.min.js',r=>r.fulfill({path:path.resolve(three),contentType:'text/javascript'}));
    if(kind==='child') for(const f of ['models/child9/practical.js']) await p.addInitScript({content:rd(f)});
    let html=pageOf(c.page,kind); if(kind==='child'&&c.page==='roll') html=TOEFIX(html); if(kind==='child') html=html.replace('function buildMannequin',()=>rd('lib/child.js')+'\nfunction buildMannequin');
    const f=path.join(require('os').tmpdir(),`bake_${process.pid}_${c.id}_${kind}.html`); fs.writeFileSync(f,html); await p.goto('file://'+f); await p.waitForFunction(()=>window.__motion);
    const r=await p.evaluate(({c,kind})=>{ if(c.tech) window.__motion.tech(c.tech); const M=window.__motion, G=window.__fig, D=Math.PI/180, V=()=>new THREE.Vector3(), fps=30, N=Math.round(M.DUR*fps)+1;
      const J={}; Object.keys(M.J).forEach(n=>J[n]=M.J[n]); ['R','L'].forEach(s=>{ const F=G.fingers[s]; J['f0a'+s]=F.thumb.tb; J['f0b'+s]=F.thumb.tj; F.forEach((f,i)=>{J[`f${i+1}a${s}`]=f.base;J[`f${i+1}b${s}`]=f.j2;}); });
      const names=Object.keys(J), body=J.pelvis.parent, floor=c.floor, S=[];
      for(let i=0;i<N;i++){ M.setPose(Math.min(M.DUR,i/fps)); body.updateMatrixWorld(true); const p=V(),q=new THREE.Quaternion(),s=V(); body.matrixWorld.decompose(p,q,s); S.push({p,q,pel:J.pelvis.position.clone(),r:names.map(n=>J[n].quaternion.clone())}); }
      const log={};
      if(kind==='child'){ // 仕上げ
        const m=G.body0, at=m.geometry.attributes, n=at.position.count, W=at.skinWeight.array, I=at.skinIndex.array, nm=window.CHILD9.meta.names, reg=new Uint8Array(n);
        for(let i=0;i<n;i++){ const b=nm[I[i*4]]; reg[i]=/^(wr|f\d)/.test(b)?(b.endsWith('R')?1:2):/^(an|to)/.test(b)?(b.endsWith('R')?3:4):0; }
        const root=G.root, sc=new THREE.Scene(); while(body.parent&&body.parent!==root) break; 
        const apply=s=>{ const inv=body.parent?new THREE.Matrix4().copy(body.parent.matrixWorld).invert():new THREE.Matrix4(); new THREE.Matrix4().multiplyMatrices(inv,new THREE.Matrix4().compose(s.p,s.q,V().set(1,1,1))).decompose(body.position,body.quaternion,V()); J.pelvis.position.copy(s.pel); names.forEach((k,i)=>J[k].quaternion.copy(s.r[i])); root.updateMatrixWorld(true); m.skeleton.update(); };
        const v=V(), low=R=>{ let mn=9; for(let i=0;i<n;i++){ if(R&&reg[i]!==R) continue; m.boneTransform(i,v); v.multiplyScalar(1/255); v.applyMatrix4(m.matrixWorld); if(v.y<mn) mn=v.y; } return mn; };
        const gauss=(a,s)=>{ const k=Math.ceil(s*3), o=[]; for(let i=0;i<a.length;i++){ let t=0,w=0; for(let j=-k;j<=k;j++){ const x=a[Math.max(0,Math.min(a.length-1,i+j))], g=Math.exp(-j*j/(2*s*s)); t+=x*g; w+=g; } o.push(t/w); } return o; };
        const bend=(R,jn,lo,hi)=>{ const k=names.indexOf(jn), ang=[]; S.forEach(s=>{ apply(s); let best=0, l0=low(R); if(l0<floor-.004){ let bl=l0; for(let a=lo;a<=hi;a+=6){ J[jn].quaternion.copy(s.r[k]).multiply(new THREE.Quaternion().setFromAxisAngle(V().set(1,0,0),a*D)); root.updateMatrixWorld(true); m.skeleton.update(); const l=low(R); if(l>bl+.002&&(bl<floor-.004||Math.abs(a)<Math.abs(best)&&l>=floor-.004)){ bl=l; best=a; } } } ang.push(best); });
          const g=gauss(ang,1.2); S.forEach((s,i)=>{ if(Math.abs(g[i])>.3) s.r[k].multiply(new THREE.Quaternion().setFromAxisAngle(V().set(1,0,0),g[i]*D)); }); return Math.max(...ang.map(Math.abs)); };
        const before=S.map(s=>{apply(s);return low(0);});
        if(c.roll){ const dy=S.map((s,i)=>{ const t=i/fps, r=.10, w=Math.max(0,Math.min(1,(t-c.roll[0])/r+.5,(c.roll[1]-t)/r+.5)); return (floor-before[i])*w; }), g=gauss(dy,1.3); S.forEach((s,i)=>s.p.y+=g[i]); }
        // 前転の手首：ページは手のひらを床に付けたまま体が手の上を越えるので、手首が一回りしてしまう。限度で止め、手を床から離す（前後はならす）
        if(c.roll) ['R','L'].forEach(sd=>{ const k=names.indexOf('wr'+sd), X=V().set(1,0,0), hit=new Set(), L0=G.LIM; let prev=0;
          S.forEach((s,i)=>{ const w=V().set(0,-1,0).applyQuaternion(s.r[k]); let a=Math.atan2(w.z,-w.y)/D; while(a-prev>180) a-=360; while(a-prev<-180) a+=360; prev=a; const t=a>L0.wristFlex?L0.wristFlex:a<-L0.wristExt?-L0.wristExt:a;
            if(t!==a&&a>-300){ hit.add(i); s.r[k].premultiply(new THREE.Quaternion().setFromAxisAngle(X,-(t-a)*D)); } });
          for(let it=0;it<6;it++){ const o=S.map(s=>s.r[k].clone()); S.forEach((s,i)=>{ if(!i||i===S.length-1) return; let near=false; for(let j=-4;j<=4;j++) near=near||hit.has(i+j); if(near) s.r[k].copy(o[i-1].clone().slerp(o[i+1],.5).slerp(o[i],.5)); }); }
          log['clamp'+sd]=hit.size; });
        log.wrR=bend(1,'wrR',-G.LIM.wristFlex,G.LIM.wristExt); log.wrL=bend(2,'wrL',-G.LIM.wristFlex,G.LIM.wristExt); 
        // 足：床をくぐる分だけ、足首を持ち上げて脚を解き直す（足の向きは変えない）
        const M0=window.CHILD9.meta.joints, T1=-M0.knR[1], T2=-M0.anR[1];
        const raise=(R,sd)=>{ const pen=S.map(s=>{apply(s);return Math.max(0,floor-.002-low(R));}), dil=pen.map((x,i)=>Math.max(x,pen[i-1]||0,pen[i+1]||0)), g=gauss(dil,1.2); let mx=0;
          S.forEach((s,i)=>{ if(g[i]<.001) return; mx=Math.max(mx,g[i]); apply(s); const hp=J['hp'+sd],kn=J['kn'+sd],an=J['an'+sd], A=an.getWorldPosition(V()), Q=an.getWorldQuaternion(new THREE.Quaternion()), K=hp.parent.worldToLocal(kn.getWorldPosition(V()));
            A.y+=g[i]; const a=hp.parent.worldToLocal(A.clone()), pole=K.sub(hp.position.clone().lerp(a,T1/(T1+T2))); if(pole.lengthSq()<1e-6) pole.set(0,0,1); G.solve2(hp,kn,a,pole.normalize(),T1,T2,1); root.updateMatrixWorld(true);
            an.quaternion.copy(kn.getWorldQuaternion(new THREE.Quaternion()).invert().multiply(Q)); ['hp','kn','an'].forEach(k=>s.r[names.indexOf(k+sd)].copy(J[k+sd].quaternion)); }); return +(mx*100).toFixed(1); };
        // 前転の手：手首を限度で止めた分、床をくぐる手を、ひじを曲げて持ち上げる（手首の角度は変えない）
        const raiseArm=(R,sd)=>{ let mx=0; for(let it=0;it<5;it++){ const pen=S.map(s=>{apply(s);return Math.max(0,floor-.002-low(R));}), g=gauss(pen.map((x,i)=>Math.max(x,pen[i-1]||0,pen[i+1]||0)),1.2); if(Math.max(...pen)<.006) break;
          S.forEach((s,i)=>{ if(g[i]<.001) return; mx=Math.max(mx,g[i]); apply(s); const sh=J['sh'+sd],el=J['el'+sd],wr=J['wr'+sd], A=wr.getWorldPosition(V()), K=sh.parent.worldToLocal(el.getWorldPosition(V())); A.y+=g[i];
            const a=sh.parent.worldToLocal(A), A1=-M0.elR[1], A2=-M0.wrR[1], pole=K.sub(sh.position.clone().lerp(a,A1/(A1+A2))); if(pole.lengthSq()<1e-6) pole.set(0,0,-1); G.solve2(sh,el,a,pole.normalize(),A1,A2,-1); ['sh','el'].forEach(k=>s.r[names.indexOf(k+sd)].copy(J[k+sd].quaternion)); }); } return +(mx*100).toFixed(1); };
        if(c.roll){ log.armR=raiseArm(1,'R'); log.armL=raiseArm(2,'L'); }
        log.anR=raise(3,'R'); log.anL=raise(4,'L');
        const after=S.map(s=>{apply(s);return low(0);}), cm=a=>a.map(x=>+((x-floor)*100).toFixed(1)); log.lowBefore=cm(before); log.lowAfter=cm(after); }
      const e=(arr,k)=>{ const a=new Int16Array(arr.map(x=>Math.round(x*k))); let s=''; new Uint8Array(a.buffer).forEach(x=>s+=String.fromCharCode(x)); return btoa(s); };
      const Q=[]; S.forEach((s,i)=>s.r.concat([s.q]).forEach((q,j)=>{ const pq=i?(S[i-1].r.concat([S[i-1].q]))[j]:null; if(pq&&q.dot(pq)<0) q.set(-q.x,-q.y,-q.z,-q.w); Q.push(q.x,q.y,q.z,q.w); }));
      return {data:{n:N,dur:M.DUR,floor,names,q:e(Q,32767),p:e(S.flatMap(s=>[s.p.x,s.p.y,s.p.z]),8192)},log}; },{c,kind}); await p.close(); fs.unlinkSync(f); return r; };
  await Promise.all(CLIPS.map(async c=>{ const [now,child]=await Promise.all([one(c,'now'),one(c,'child')]); out.clips[c.id]={name:c.name,now:now.data,child:child.data}; console.log(c.name,JSON.stringify(child.log)); }));
  const o={fps:out.fps,clips:{}}; CLIPS.forEach(c=>o.clips[c.id]=out.clips[c.id]);
  fs.writeFileSync(path.join(R,'models/child9/motions.js'),'// 生成物：tools/child/bake.js で作る。直接直さない\nwindow.CHILD9_MOTION='+JSON.stringify(o)+';\n'); await b.close(); })();
