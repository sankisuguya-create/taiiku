// 子どもの人形（小3くらい）。docs/child-model.md が仕様。lib/mannequin.js の後に読む。
// buildMannequin と同じ口（J_・armIK・solve2・dims など）を返すので、動きのページは作り方を変えずに差し替えられる。
// 骨組み・動き・可動域は1つ。見た目だけを 'use'（実用版）／'ref'（基準：体操服）／'bone'（骨）／'muscle'（骨と筋肉）で替える。
function buildChild(THREE, css, opts){
  opts=opts||{}; const DATA=opts.data||window.CHILD9, REF=opts.ref||window.CHILD9_REF, M=DATA.meta, D=Math.PI/180;
  const MQ=buildMannequin(THREE,css), J_=MQ.J_, root=MQ.root;
  // 今の人形の形を外し、関節の位置を子どもの値にする
  const drop=[]; root.traverse(o=>{ if(o.isMesh) drop.push(o); }); drop.forEach(o=>o.parent.remove(o));
  const at=(o,n)=>o.position.set(...M.joints[n]);
  Object.keys(J_).forEach(n=>{ if(M.joints[n]) at(J_[n],n); });
  const bones={}; Object.keys(J_).forEach(n=>bones[n]=J_[n]);
  ['R','L'].forEach(sd=>{ const F=MQ.fingers[sd], sx=sd==='R'?-1:1;
    at(F.thumb.tb,'f0a'+sd); at(F.thumb.tj,'f0b'+sd); bones['f0a'+sd]=F.thumb.tb; bones['f0b'+sd]=F.thumb.tj;
    F.forEach((f,i)=>{ at(f.base,`f${i+1}a${sd}`); at(f.j2,`f${i+1}b${sd}`); bones[`f${i+1}a${sd}`]=f.base; bones[`f${i+1}b${sd}`]=f.j2; });
    F.forEach((f,i)=>{ if(f.tip&&M.tips) f.tip.position.set(0,-M.tips['f'+(i+1)],0); }); if(F.thumb.tip&&M.tips) F.thumb.tip.position.set(0,-M.tips.f0,0);
    F.thumb.tb.rotation.set(-0.3,0,F.thumb.sx*35*D);   // 親指は開いておく（動きのページが向きを決め直す）
    const palm=-M.joints['f2a'+sd][1]; MQ.handC[sd].position.set(0,-palm*0.9,0); MQ.palmC[sd].position.set(0,-palm*0.5,0.018);
    // ひねりを分ける補助の骨：肩・股関節・前腕の付け根では、ひねりを一部だけ皮膚に伝える（雑巾をしぼったような形を防ぐ）
    [['shT','sh'],['hpT','hp'],['frT','fr']].forEach(([h,src])=>{ const g=new THREE.Group(); at(g,h+sd); J_[src+sd].parent.add(g); bones[h+sd]=g; }); });
  // 肩甲骨：腕を上げると、鎖骨の上がりに加えて自分でも上へ回る。子ども（4〜9歳）の実測は腕の25→125°で約44°だが、肩の関節が内へ寄らないこの骨組みでは下の角が皮膚から出るので、足すのは10°まで。docs/child-model.md
  const scx={}; ['R','L'].forEach(sd=>{ const g=new THREE.Group(); at(g,'sc'+sd); J_['cl'+sd].add(g); bones['sc'+sd]=g; scx[sd]=new THREE.Vector3((sd==='R'?1:-1)*.5,0,.866); });
  const va=new THREE.Vector3(); function scapula(sd){ const sx=sd==='R'?-1:1, c=J_['cl'+sd].quaternion; va.set(0,-1,0).applyQuaternion(J_['sh'+sd].quaternion).applyQuaternion(c);
    const th=Math.acos(Math.max(-1,Math.min(1,-va.y)))/D, want=Math.min(60,Math.max(0,th-25)*.44), have=2*Math.atan2(c.z,c.w)/D*sx; bones['sc'+sd].quaternion.setFromAxisAngle(scx[sd],sx*Math.max(0,Math.min(10,want-have))*D); }
  const TW=[['shT','sh',0.35],['hpT','hp',0.5],['frT','fr',0.5]], qt=new THREE.Quaternion(), qi=new THREE.Quaternion();
  function helpers(){ ['R','L'].forEach(sd=>TW.forEach(([h,s,k])=>{ const q=J_[s+sd].quaternion; let a=2*Math.atan2(q.y,q.w); a=Math.atan2(Math.sin(a),Math.cos(a));
    // q＝向き×ひねり。ひねりのうち (1−k) を取り除く
    qt.set(0,Math.sin(-a*(1-k)/2),0,Math.cos(a*(1-k)/2)); bones[h+sd].quaternion.copy(q).multiply(qt); })); scapula('R'); scapula('L'); }
  const _umw=root.updateMatrixWorld; root.updateMatrixWorld=function(f){ helpers(); _umw.call(root,f); };
  // ---- 形（骨組みに結びつけた面） ----
  const list=M.names.map(n=>bones[n]), rest=[];
  M.names.forEach((n,i)=>{ const p=M.parent[i], q=new THREE.Vector3(...M.joints[n]); if(p>=0) q.add(rest[p]); rest.push(q); });
  const skel=new THREE.Skeleton(list, rest.map(p=>new THREE.Matrix4().makeTranslation(-p.x,-p.y,-p.z)));
  const bytes=s=>{const b=atob(s),a=new Uint8Array(b.length);for(let i=0;i<b.length;i++)a[i]=b.charCodeAt(i);return a;};
  function geom(d,pal){ const g=new THREE.BufferGeometry(), q=new Int16Array(bytes(d.p).buffer), p=new Float32Array(q.length); for(let i=0;i<q.length;i++)p[i]=q[i]/32767*2.5;
    g.setAttribute('position',new THREE.BufferAttribute(p,3)); const ib=bytes(d.i).buffer; g.setIndex(new THREE.BufferAttribute(d.big?new Uint32Array(ib):new Uint16Array(ib),1));
    g.setAttribute('skinIndex',new THREE.BufferAttribute(bytes(d.j),4)); g.setAttribute('skinWeight',new THREE.BufferAttribute(bytes(d.w),4,true));
    if(d.nr) g.setAttribute('normal',new THREE.BufferAttribute(new Int8Array(bytes(d.nr).buffer),3,true)); else g.computeVertexNormals();
    if(pal&&d.c){ const c=bytes(d.c), P=pal.map(h=>new THREE.Color(h)), a=new Float32Array(c.length*3); c.forEach((k,i)=>P[k].toArray(a,i*3)); g.setAttribute('color',new THREE.BufferAttribute(a,3)); }
    return g; }
  const sets={use:[],ref:[],bone:[],muscle:[]};
  function skin(d,mat,kinds,pal){ const m=new THREE.SkinnedMesh(geom(d,pal),mat); m.frustumCulled=false; root.add(m); m.bind(skel,new THREE.Matrix4()); kinds.forEach(k=>sets[k].push(m)); return m; }
  const vc=()=>new THREE.MeshLambertMaterial({vertexColors:true,skinning:true}), pl=(c,o)=>new THREE.MeshLambertMaterial(Object.assign({color:c,skinning:true},o||{}));
  // 実用版の色は今のドール型と同じ約束：右＝濃い青灰、左＝明るい灰、腕の裏＝濃い、手のひら・顔の正面＝肌色
  const PALH=['#c9d1da','#d4dbe2','#4f6f9a','#dce5ee','#243f66','#8fa6bf','#e8c4a0','#8e9aa7','#e8b98e','#75818d','#f1f4f7','#9aa6b2','#1a1a1a'], body=skin(DATA.use.body,vc(),['use'],PALH);
  // 筋肉の色：3つの濃さ（隣どうしを見分ける）×5段（筋→腱の白さ）
  const MUS=[]; ['#a8433b','#b9524a','#97382f'].forEach(h=>{ for(let i=0;i<5;i++) MUS.push('#'+new THREE.Color(h).lerp(new THREE.Color('#e6ddd0'),i/4*.92).getHexString()); });
  const made={}; // 基準の形は、使う時に初めて組み立てる
  function need(k){ if(!REF||made[k]) return; made[k]=1;
    if(k==='ref'){ skin(REF.skin,vc(),['ref'],['#eec3a0','#fbfcfd','#2b4775','#3a302c','#f4f5f7']); skin(REF.mask,vc(),['ref'],['#f6f4ee','#e8b98e','#d9d5ca','#1a1a1a']); }
    if(k==='bone'||k==='muscle'){ if(!made.B){ made.B=1; skin(REF.bone,vc(),['bone','muscle'],['#e9dfc6','#c3d3da','#5f9fc4','#fbfaf4']); skin(REF.shell||REF.skin,pl('#7fa8cf',{transparent:true,opacity:0.16,depthWrite:false}),['bone','muscle']); }
      if(k==='muscle') skin(REF.muscle,vc(),['muscle'],MUS); } }
  // 体操服：実用版の面を、すそ・そで・えり・くつ下・髪の線で切り分けて塗る。線の位置は精巧版（tools/child/build.py）と同じ。初めて使う時に1回だけ作る
  sets.gym=[]; sets.stick=[];
  function gymLook(){ const g=body.geometry, A=n=>g.attributes[n].array, N=M.names.length, k=M.scale, hd=M.names.indexOf('head'), armB=M.names.map(n=>/^(sh|el|fr|wr|f\d)/.test(n)), r=n=>rest[M.names.indexOf(n)], P=['#eec3a0','#fbfcfd','#2b4775','#3a302c','#f4f5f7'].map(h=>new THREE.Color(h));
    const T=new THREE.Color(), v=[], cls=bytes(DATA.use.body.c); let mask0=cls.length; while([8,10,11,12].includes(cls[mask0-1])) mask0--;   // お面の点は最後にまとまっている
       // 1点＝位置・法線・関節の重み・もとの色・お面か
    for(let i=0;i<A('position').length/3;i++){ const w=new Float32Array(N); for(let h=0;h<4;h++) w[A('skinIndex')[i*4+h]]+=A('skinWeight')[i*4+h]/255; T.fromArray(A('color'),i*3); if(i>=mask0) T.set({8:'#e8b98e',10:'#f6f4ee',11:'#d9d5ca',12:'#1a1a1a'}[cls[i]]); v.push({p:[0,1,2].map(h=>A('position')[i*3+h]),n:[0,1,2].map(h=>A('normal')[i*3+h]/127),w,c:T.toArray(),m:i>=mask0}); }
    const sum=(q,f)=>{ let t=0; for(let b=0;b<N;b++) if(f(b)) t+=q.w[b]; return t; }, H=r('head'), K=r('neck'), lerpY=(a,b,u)=>r(a).y+(r(b).y-r(a).y)*u, hem=lerpY('hpL','knL',.55), cuff=lerpY('shL','elL',.55), belt=r('spine').y+.012*k, sock=r('anL').y+.014*k;
    const arm=q=>sum(q,b=>armB[b])-.5, head=q=>q.w[hd]-.5, collar=q=>K.y+.004*k+.15*(K.z-q.p[2])-q.p[1], hair=q=>{ const x=Math.abs(q.p[0]-H.x), y=q.p[1]-H.y, z=q.p[2]-H.z; return y-Math.min(.004*k+.95*(z-.012*k),.074*k+.1*x); };
    const F=[]; for(let t=0;t<g.index.count;t+=3) F.push([0,1,2].map(h=>v[g.index.array[t+h]]));
    const mid=(a,b,u)=>({p:a.p.map((x,h)=>x+(b.p[h]-x)*u),n:a.n.map((x,h)=>x+(b.n[h]-x)*u),w:a.w.map((x,h)=>x+(b.w[h]-x)*u),c:a.c,m:a.m});
    function cut(list,f,on){ const out=[]; list.forEach(t=>{ if(t[0].m||!on(t)) return out.push(t); const d=t.map(f), s=d.map(x=>x>=0); if(s[0]===s[1]&&s[1]===s[2]) return out.push(t); const i=s[0]===s[1]?2:s[0]===s[2]?1:0, a=t[i],b=t[(i+1)%3],c=t[(i+2)%3], da=d[i],db=d[(i+1)%3],dc=d[(i+2)%3], x=mid(a,b,da/(da-db)), y=mid(a,c,da/(da-dc)); out.push([a,x,y],[x,b,c],[x,c,y]); }); return out; }
    const avg=(t,f)=>(f(t[0])+f(t[1])+f(t[2]))/3, isArm=t=>avg(t,arm)>0, trunk=t=>!isArm(t)&&avg(t,head)<0, Y=h=>q=>q.p[1]-h;
    let L=cut(F,hair,t=>avg(t,head)>-.45); L=cut(L,Y(cuff),isArm); L=cut(L,collar,t=>!isArm(t)&&avg(t,q=>q.p[1])>r('chest').y); L=cut(L,Y(belt),trunk); L=cut(L,Y(hem),trunk); L=cut(L,Y(sock),trunk);
    const wear=[]; const pos=[],nor=[],col=[],si=[],sw=[],ix=[],seen=new Map(); L.forEach(t=>{ const y=avg(t,q=>q.p[1]), kind=isArm(t)?(y>=cuff?1:0):avg(t,hair)>=0&&avg(t,head)>-.45&&y>H.y?3:avg(t,collar)<0?0:y>=belt?1:y>=hem?2:y>=sock?0:4;
      wear.push(kind===1||kind===2||kind===3);
      t.forEach(q=>{ const id=[...q.p,...q.n].map(x=>x.toFixed(4)).join()+(q.m?q.c.join():kind); if(seen.has(id)) return ix.push(seen.get(id)); seen.set(id,pos.length/3); ix.push(pos.length/3);   // 同じ点は1つにまとめる
        pos.push(...q.p); nor.push(...q.n); col.push(...(q.m?q.c:P[kind].toArray())); const o=Array.from(q.w,(x,b)=>[x,b]).sort((a,b)=>b[0]-a[0]).slice(0,4), z=o.reduce((a,b)=>a+b[0],0); o.forEach(([x,b])=>{ si.push(b); sw.push(x/z); }); }); });
    const h=new THREE.BufferGeometry(); h.setAttribute('position',new THREE.Float32BufferAttribute(pos,3)); h.setAttribute('normal',new THREE.Float32BufferAttribute(nor,3)); h.setAttribute('color',new THREE.Float32BufferAttribute(col,3)); h.setAttribute('skinIndex',new THREE.Uint16BufferAttribute(si,4)); h.setAttribute('skinWeight',new THREE.Float32BufferAttribute(sw,4)); h.setIndex(ix); h.userData.wear=wear;
    add(h,vc(),'gym'); }
  function add(g,mat,k){ const m=new THREE.SkinnedMesh(g,mat); m.frustumCulled=false; root.add(m); m.bind(skel,new THREE.Matrix4()); sets[k].push(m); return m; }
  // 骨組み：関節（点）と骨（棒）。右＝濃い青、左＝明るい青。まわりに体を薄く重ねる
  function stickLook(){ const pos=[],nor=[],col=[],si=[],ix=[], up=new THREE.Vector3(0,1,0), put=(g,b,c)=>{ const o=pos.length/3, C=new THREE.Color(c); pos.push(...g.attributes.position.array); nor.push(...g.attributes.normal.array); for(let i=0;i<g.attributes.position.count;i++){ col.push(C.r,C.g,C.b); si.push(b,0,0,0); } ix.push(...Array.from(g.index.array,x=>x+o)); };
    const side=n=>/R$/.test(n)?'#1f4b99':/L$/.test(n)?'#5fa8e6':'#55636e', rod=(a,c,b,w,r)=>{ const d=c.clone().sub(a), l=d.length(); if(l<.02) return; put(new THREE.CylinderGeometry(r,r,l,8).applyMatrix4(new THREE.Matrix4().makeRotationFromQuaternion(new THREE.Quaternion().setFromUnitVectors(up,d.normalize()))).translate((a.x+c.x)/2,(a.y+c.y)/2,(a.z+c.z)/2),b,w); };
    M.names.forEach((n,i)=>{ if(/^(shT|hpT|frT|sc|fr)/.test(n)||/^f\db/.test(n)) return; const f=/^f\da/.test(n); let p=M.parent[i]; if(p>=0) rod(rest[p],rest[i],p,side(n),f?.004:.011); if(!f) put(new THREE.SphereGeometry(.02,12,8).translate(rest[i].x,rest[i].y,rest[i].z),i,'#e0761c'); });
    const hi=M.names.indexOf('head'), c=rest[hi].clone().add(new THREE.Vector3(...M.headC)); rod(rest[hi],c,hi,'#55636e',.011); put(new THREE.SphereGeometry(.03,12,8).translate(c.x,c.y,c.z),hi,'#55636e');
    const g=new THREE.BufferGeometry(); g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3)); g.setAttribute('normal',new THREE.Float32BufferAttribute(nor,3)); g.setAttribute('color',new THREE.Float32BufferAttribute(col,3)); g.setAttribute('skinIndex',new THREE.Uint16BufferAttribute(si,4)); g.setAttribute('skinWeight',new THREE.Float32BufferAttribute(si.map((x,i)=>i%4?0:1),4)); g.setIndex(ix);
    add(g,vc(),'stick'); const m=vc(); m.transparent=true; m.opacity=.22; m.depthWrite=false; add(body.geometry,m,'stick').renderOrder=2; }
  // 左右の印：右の手首と足首に赤、左に青のバンド（どの見た目でも同じ。利用者の指定）。実用版の面をその高さで輪切りにし、いちばん外側から少し浮かせて巻く
  const BAND={R:'#D32F1E',L:'#1A5FD0'};
  (function bands(){ const g=body.geometry, P=g.attributes.position.array, I=g.index.array, sj=g.attributes.skinIndex.array, sw=g.attributes.skinWeight.array, k=M.scale, pos=[],col=[],si=[],wt=[],ix=[], NA=16, r=n=>rest[M.names.indexOf(n)];
    const top=v=>{ let b=0; for(let h=1;h<4;h++) if(sw[v*4+h]>sw[v*4+b]) b=h; return M.names[sj[v*4+b]]; };
    ['R','L'].forEach(sd=>[['wr','el',/^(el|frT?|wr)[RL]$/,.006,.040],['an','kn',/^(kn|an)[RL]$/,.018,.056]].forEach(([j,up,re,lo,hi])=>{
      const a=r(j+sd), b=r(up+sd), T=[], W={}; for(let t=0;t<I.length;t+=3){ const v=[I[t],I[t+1],I[t+2]]; if(v.every(q=>{ const n=top(q); return re.test(n)&&n.endsWith(sd); })) T.push(v); }
      const y0=a.y+lo*k, y1=a.y+hi*k; T.flat().forEach(v=>{ const y=P[v*3+1]; if(y>y0-.03&&y<y1+.03) for(let h=0;h<4;h++) W[sj[v*4+h]]=(W[sj[v*4+h]]||0)+sw[v*4+h]; });
      const w=Object.entries(W).sort((p,q)=>q[1]-p[1]).slice(0,4), ws=w.reduce((p,q)=>p+q[1],0); while(w.length<4) w.push([0,0]);
      const ring=y=>{ const u=(y-a.y)/(b.y-a.y), cx=a.x+(b.x-a.x)*u, cz=a.z+(b.z-a.z)*u, S=[], R=new Array(NA).fill(0); T.forEach(v=>{ const q=[]; for(let e=0;e<3;e++){ const m=v[e]*3,n=v[(e+1)%3]*3, d=P[m+1]-y, f=P[n+1]-y; if(d*f<0){ const s=d/(d-f); q.push([P[m]+(P[n]-P[m])*s-cx,P[m+2]+(P[n+2]-P[m+2])*s-cz]); } } if(q.length===2) S.push(q); });
        for(let i=0;i<NA;i++){ const c=Math.cos(i/NA*2*Math.PI), s=Math.sin(i/NA*2*Math.PI); S.forEach(([m,n])=>{ const ex=n[0]-m[0], ez=n[1]-m[1], de=c*ez-s*ex; if(Math.abs(de)<1e-9) return; const t=(m[0]*ez-m[1]*ex)/de, h=(m[0]*s-m[1]*c)/de; if(t>0&&h>=-1e-6&&h<=1+1e-6) R[i]=Math.max(R[i],t); }); } return {cx,cz,R}; };
      const C=new THREE.Color(BAND[sd]), rows=[[0,-.002],[.06,.0055],[.94,.0055],[1,-.002]], o=pos.length/3; rows.forEach(([u,d])=>{ const y=y0+(y1-y0)*u, q=ring(y); for(let i=0;i<NA;i++){ const t=i/NA*2*Math.PI, R=q.R[i]+d*k; pos.push(q.cx+Math.cos(t)*R,y,q.cz+Math.sin(t)*R); col.push(C.r,C.g,C.b); w.forEach(([b,x])=>{ si.push(+b); wt.push(x/ws); }); } });
      for(let m=0;m<rows.length-1;m++) for(let i=0;i<NA;i++){ const A=o+m*NA+i,B=o+m*NA+(i+1)%NA; ix.push(A,A+NA,B,B,A+NA,B+NA); } }));
    const h=new THREE.BufferGeometry(); h.setAttribute('position',new THREE.Float32BufferAttribute(pos,3)); h.setAttribute('color',new THREE.Float32BufferAttribute(col,3)); h.setAttribute('skinIndex',new THREE.Uint16BufferAttribute(si,4)); h.setAttribute('skinWeight',new THREE.Float32BufferAttribute(wt,4)); h.setIndex(ix); h.computeVertexNormals();
    const m=add(h,vc(),'use'); Object.keys(sets).forEach(n=>{ if(n!=='use') sets[n].push(m); }); })();
  let kind='use';
  function setSkin(k){ kind=sets[k]&&(['use','stick','gym'].includes(k)||REF)?k:'use'; if(kind==='gym'&&!made.gym&&(made.gym=1)) gymLook(); if(kind==='stick'&&!made.stick&&(made.stick=1)) stickLook(); need(kind); const on=new Set(sets[kind]); Object.values(sets).forEach(a=>a.forEach(m=>{m.visible=on.has(m);})); }
  setSkin(opts.kind||'use');
  // ---- 寸法と逆運動学（子どもの長さ） ----
  const ln=n=>-M.joints[n][1], A1=ln('elR'), A2=ln('wrR'), T1=ln('knR'), T2=ln('anR'), hipY=M.joints.pelvis[1], ankleH=hipY-T1-T2;
  const dims={L1:A1,L2:A2,T1,T2,hipY,chestH:M.joints.neck[1],ankleH,ball:M.joints.toR[2],footH:ankleH};
  const headMesh=MQ.headMesh; J_.head.add(headMesh); headMesh.material=new THREE.MeshBasicMaterial({visible:false}); headMesh.scale.set(...M.headR); headMesh.position.set(...M.headC); // 頭の大きさの目安（描かない。転がり・重心の計算用）
  function armIK(sd,target,pole){ J_['cl'+sd].rotation.set(0,0,0); J_['fr'+sd].quaternion.set(0,0,0,1);
    for(let it=0;it<3;it++){ root.updateMatrixWorld(true); MQ.solve2(J_['sh'+sd],J_['el'+sd],J_['cl'+sd].worldToLocal(target.clone()),pole,A1,A2,-1); if(it<2) MQ.applyRhythm(sd); }
    root.updateMatrixWorld(true); }
  // ---- 可動域（度）。出典と年齢は docs/child-model.md。背骨の横曲げとひねり・鎖骨・指は子どもの値が見つからず、今の人形の一般値のまま ----
  const LIM={hipFlex:136,hipExt:23,hipAbd:46,hipAdd:24,hipRot:45,knee:146,ankleUp:20,ankleLoad:50,ankleDown:58,shoulder:175,neckFlex:70,neckExt:81,neckRot:81,neckSide:52,trunkFlex:70,trunkExt:41,elbow:151,pron:81,sup:90,
    wristFlex:78,wristExt:76,wristRad:22,wristUln:37,
    hipStraight:79, hipPerKnee:0.42};   // 太ももの裏（ハムストリングス）：ひざ0°で79°、ひざ26°で90°。股関節の曲げ ≦ 79°＋ひざの曲げ×0.42
  const ROM=Object.assign({},MQ.ROM,{knR:{x:[0,LIM.knee]},knL:{x:[0,LIM.knee]},elR:{x:[-LIM.elbow,0]},elL:{x:[-LIM.elbow,0]},
    // 手のひらが前（回外しきった形）が0。回内の向きへ 回内＋回外 の全範囲、反対へはほとんど回らない
    frR:{x:[0,0],y:[-5,LIM.pron+LIM.sup],z:[0,0]},frL:{x:[0,0],y:[-LIM.pron-LIM.sup,5],z:[0,0]},
    // 首：曲げ70・反り81（3〜9歳）、ひねり81・横52（6〜12歳）。首の根もと（neck）と頭の付け根（head）への分け方は仮定（ひねりは半分強が頭の付け根）
    neck:{x:[-51,48],y:[-37,37],z:[-40,40]}, head:{x:[-30,22],y:[-44,44],z:[-12,12]},
    // 背骨：腰の曲げ56・反り22（5〜11歳）＋胸の曲げ14・反り19（若い大人）を、3つの関節に分ける
    spine:Object.assign({},MQ.ROM.spine,{x:[-12,33]}), spine2:Object.assign({},MQ.ROM.spine2,{x:[-16,25]}), chest:Object.assign({},MQ.ROM.chest,{x:[-13,12]})});
  Object.assign(MQ.ROM,ROM);   // distributeTwist・bendSpine・aimHead が見る表も同じにする
  // 床についた足：足首が体重をかけた時の限り（50°）まで曲がったら、母指球を床に残してかかとを浮かせる
  const lift={R:0,L:0}, v_=()=>new THREE.Vector3(), q_=()=>new THREE.Quaternion();
  const dorsi=sd=>Math.asin(Math.max(-1,Math.min(1,v_().set(0,0,1).applyQuaternion(J_['an'+sd].quaternion).y)))/D;
  function toeFlat(sd,w){ lift[sd]=0; root.updateMatrixWorld(true); const an=J_['an'+sd], kn=J_['kn'+sd], hp=J_['hp'+sd], lim=LIM.ankleUp+(LIM.ankleLoad-LIM.ankleUp)*w;
    if(w>0.02&&dorsi(sd)>lim){ const A0=an.getWorldPosition(v_()), B=J_['to'+sd].getWorldPosition(v_()), Q0=an.getWorldQuaternion(q_()), ax=v_().set(1,0,0).applyQuaternion(Q0);
      const kp=hp.parent.worldToLocal(kn.getWorldPosition(v_())), ap=hp.parent.worldToLocal(A0.clone()), pole=kp.sub(hp.position.clone().lerp(ap,T1/(T1+T2))); if(pole.lengthSq()<1e-6) pole.set(0,0,1); pole.normalize();
      const put=f=>{ const r=q_().setFromAxisAngle(ax,f*D), A=A0.clone().sub(B).applyQuaternion(r).add(B); MQ.solve2(hp,kn,hp.parent.worldToLocal(A),pole,T1,T2,1); root.updateMatrixWorld(true);
        an.quaternion.copy(kn.getWorldQuaternion(q_()).invert().multiply(r.multiply(Q0))); an.updateMatrixWorld(true); return dorsi(sd)-lim; };
      let lo=0, hi=75; for(let i=0;i<9;i++){ const m=(lo+hi)/2; if(put(m)>0) lo=m; else hi=m; } put(hi); lift[sd]=hi; root.updateMatrixWorld(true); }
    MQ.toeFlat(sd,w); }
  // ---- 体の重さ：体節ごとの 質量の割合・重心・慣性（作り方は tools/child/inertia.py）。人形は実物の M.scale 倍の大きさなので、重力も M.scale 倍で実物と同じ落ち方になる ----
  const BODY=Object.entries(M.body).map(([n,[m,c,i]])=>({n,m,c:new THREE.Vector3(...c),i})), MASS=M.mass, G0=9.8*M.scale;
  function com(out){ root.updateMatrixWorld(true); const c=out||new THREE.Vector3(), p=new THREE.Vector3(); c.set(0,0,0); BODY.forEach(b=>{ J_[b.n].localToWorld(p.copy(b.c)); c.addScaledVector(p,b.m); }); return c; }
  const hipMax=knee=>Math.min(LIM.hipFlex,LIM.hipStraight+LIM.hipPerKnee*knee);
  // 今の姿勢の角度と、範囲を超えた分を返す
  function angles(){ const o={}; const v=new THREE.Vector3(); ['R','L'].forEach(sd=>{ v.set(0,-1,0).applyQuaternion(J_['hp'+sd].quaternion); o['hip'+sd]=Math.atan2(v.z,-v.y)/D; o['abd'+sd]=Math.asin(Math.max(-1,Math.min(1,v.x*(sd==='R'?-1:1))))/D;
      o['knee'+sd]=J_['kn'+sd].rotation.x/D; o['elbow'+sd]=-J_['el'+sd].rotation.x/D; v.set(0,0,1).applyQuaternion(J_['an'+sd].quaternion); o['ankle'+sd]=Math.asin(Math.max(-1,Math.min(1,-v.y)))/D; }); return o; }
  function over(){ const a=angles(), r=[], t=(n,v,m)=>{ if(v>m+1) r.push({name:n,value:v,limit:m}); }; ['R','L'].forEach(sd=>{ const s=sd==='R'?'右':'左', hip=((a['hip'+sd]%360)+360)%360, h=hip>250?hip-360:hip;
      t(s+'股関節の曲げ',h,hipMax(a['knee'+sd])); t(s+'股関節の反り',-h,LIM.hipExt); t(s+'ひざの曲げ',a['knee'+sd],LIM.knee); t(s+'ひじの曲げ',a['elbow'+sd],LIM.elbow); t(s+'股関節の外開き',h<60?a['abd'+sd]:0,LIM.hipAbd); t(s+'股関節の内寄せ',h<60?-a['abd'+sd]:0,LIM.hipAdd); t(s+'足首を反らす',-a['ankle'+sd],LIM.ankleLoad); t(s+'足首を伸ばす',a['ankle'+sd],LIM.ankleDown);
      const w=new THREE.Vector3(0,-1,0).applyQuaternion(J_['wr'+sd].quaternion), wf=Math.atan2(w.z,-w.y)/D; t(s+'手首の曲げ',wf,LIM.wristFlex); t(s+'手首の反り',-wf,LIM.wristExt); });
    const e=new THREE.Euler(); [['neck','首の根もと'],['head','頭の付け根'],['spine','腰'],['spine2','背中'],['chest','胸']].forEach(([n,s])=>{ e.setFromQuaternion(J_[n].quaternion,'YXZ'); [['x','反り','曲げ'],['y','ひねり','ひねり'],['z','横曲げ','横曲げ']].forEach(([k,m,p])=>{ const d=e[k]/D, [lo,hi]=ROM[n][k]; t(s+'の'+p,d,hi); t(s+'の'+m,-d,-lo); }); }); return r; }
  // 本人の目線：目の位置（頭の関節から上7.5cm・前8.5cm。tools/child/solve.py の EYE と同じ）から見る。目は頭の向きから25°まで動き、それより先は頭が向くまで見えない
  const EYE=new THREE.Vector3(0,.075*M.scale,.085*M.scale);
  function eyeCamera(cam,target){ root.updateMatrixWorld(true); const p=J_.head.localToWorld(EYE.clone()), q=J_.head.getWorldQuaternion(new THREE.Quaternion()), f=new THREE.Vector3(0,target?0:-.25,1).normalize().applyQuaternion(q), g=target?target.clone().sub(p).normalize():f.clone(), a=f.angleTo(g);
    if(a>25*D) g.copy(f).applyAxisAngle(new THREE.Vector3().crossVectors(f,g).normalize(),25*D); cam.position.copy(p); cam.up.set(0,1,0).applyQuaternion(q); cam.lookAt(p.clone().add(g)); cam.updateProjectionMatrix(); }
  // 目線を描く間は、自分の頭と、視界をふさぐ服の面を外す（手・腕・脚は残す）。服の線の無い見た目では、胴と太ももの関節につく面を外す
  const noHead=new Map();
  function showHead(on){ const hide=M.names.map(n=>/^(head|neck|pelvis|spine|chest|hp)/.test(n)), headB=M.names.map(n=>n==='head'||n==='neck'); sets[kind].forEach(m=>{ const g=m.geometry; if(!noHead.has(g)){ const a=g.index.array, si=g.attributes.skinIndex.array, w=g.attributes.skinWeight, k=w.normalized?255:1, wr=g.userData.wear, hd=wr?headB:hide, of=v=>{ let s=0; for(let i=0;i<4;i++) if(hd[si[v*4+i]]) s+=w.array[v*4+i]/k; return s; }, r=[]; for(let i=0;i<a.length;i+=3) if(!(wr&&wr[i/3])&&Math.max(of(a[i]),of(a[i+1]),of(a[i+2]))<.5) r.push(a[i],a[i+1],a[i+2]); noHead.set(g,[g.index,new THREE.BufferAttribute(new a.constructor(r),1)]); } g.setIndex(noHead.get(g)[on?0:1]); }); }
  root.updateMatrixWorld(true);
  return Object.assign({},MQ,{setSkin,dims,armIK,ROM,LIM,hipMax,angles,over,toeFlat,heelLift:lift,com,BODY,MASS,G0,rollR:M.rollR,meshes:sets,skel,body0:body,eyeCamera,showHead});
}
