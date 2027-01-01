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
  const body=skin(DATA.use.body,vc(),['use'],['#c9d1da','#d4dbe2','#4f6f9a','#dce5ee','#243f66','#8fa6bf','#e8c4a0','#8e9aa7','#e8b98e','#75818d','#f1f4f7','#9aa6b2','#1a1a1a']);
  // 筋肉の色：3つの濃さ（隣どうしを見分ける）×5段（筋→腱の白さ）
  const MUS=[]; ['#a8433b','#b9524a','#97382f'].forEach(h=>{ for(let i=0;i<5;i++) MUS.push('#'+new THREE.Color(h).lerp(new THREE.Color('#e6ddd0'),i/4*.92).getHexString()); });
  const made={}; // 基準の形は、使う時に初めて組み立てる
  function need(k){ if(!REF||made[k]) return; made[k]=1;
    if(k==='ref'){ skin(REF.skin,vc(),['ref'],['#eec3a0','#fbfcfd','#2b4775','#3a302c','#f4f5f7']); skin(REF.mask,vc(),['ref'],['#f6f4ee','#e8b98e','#d9d5ca','#1a1a1a']); }
    if(k==='bone'||k==='muscle'){ if(!made.B){ made.B=1; skin(REF.bone,vc(),['bone','muscle'],['#e9dfc6','#c3d3da','#5f9fc4','#fbfaf4']); skin(REF.shell||REF.skin,pl('#7fa8cf',{transparent:true,opacity:0.16,depthWrite:false}),['bone','muscle']); }
      if(k==='muscle') skin(REF.muscle,vc(),['muscle'],MUS); } }
  let kind='use';
  function setSkin(k){ kind=sets[k]&&(k==='use'||REF)?k:'use'; need(kind); const on=new Set(sets[kind]); Object.values(sets).forEach(a=>a.forEach(m=>{m.visible=on.has(m);})); }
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
  root.updateMatrixWorld(true);
  return Object.assign({},MQ,{setSkin,dims,armIK,ROM,LIM,hipMax,angles,over,toeFlat,heelLift:lift,com,BODY,MASS,G0,rollR:M.rollR,meshes:sets,skel,body0:body,showHead(){}});
}
