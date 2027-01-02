// 子どもの人形を何人も出すページ（大なわ）用の軽い組み方。lib/child.js の後に読む。
// 体の形・重さの割りふり・体操服・左右のバンドは buildChild と同じものを1回だけ作り、全員で使い回す。1人あたりの描画は1回。
// 指は、にぎりの形にしてから手の骨へまとめる（指の骨20本を持たない）。
// childCrew(THREE, css, {height}) → {make({hand:'run'|'turn', shirt, cap}), dims}   前は +Z、人形の右は −X。長さは height に合わせて縮めたページの座標
function childCrew(THREE, css, opts){
  const H=(opts&&opts.height)||1.34, M=window.CHILD9.meta, D=Math.PI/180, V=(x,y,z)=>new THREE.Vector3(x||0,y||0,z||0), Q=()=>new THREE.Quaternion(), base=buildChild(THREE,css,{kind:'gym'}), K=H/(1.28*M.scale), N=M.names;
  const keep=N.filter(n=>!/^f\d/.test(n)), at=new Map(keep.map((n,i)=>[n,i])), par=n=>N[M.parent[N.indexOf(n)]], rest={}; keep.forEach(n=>{ rest[n]=V(...M.joints[n]); if(par(n)) rest[n].add(rest[par(n)]); });
  const inv=keep.map(n=>new THREE.Matrix4().makeTranslation(-rest[n].x,-rest[n].y,-rest[n].z)), to=N.map(n=>at.has(n)?at.get(n):at.get('wr'+n.slice(-1))), SHIRT=new THREE.Color('#fbfcfd'), HAIR=new THREE.Color('#3a302c');
  // にぎり具合 g（0 開く〜1 こぶし）。tools/child/solve.py の grip と同じ形
  function grip(sd,g){ const F=base.fingers[sd], sx=sd==='R'?-1:1, r=(o,...s)=>{ o.quaternion.set(0,0,0,1); s.forEach(([a,d])=>o.quaternion.multiply(Q().setFromAxisAngle(V(+(a==='x'),+(a==='y'),+(a==='z')),d*D))); };
    F.forEach((f,i)=>{ const k=.91+.09*i; r(f.base,['z',sx*(1.5-i)*2],['x',-g*72*k]); r(f.j2,['x',-Math.min(100,g*(118-28*g)*k)]); }); r(F.thumb.tb,['x',-(12+26*g)],['z',sx*(38-42*g)],['y',-sx*58*g]); r(F.thumb.tj,['x',-(4+62*g)]); }
  const shapes={}, dyed={};
  function shape(hand){ if(shapes[hand]) return shapes[hand]; grip('R',hand==='turn'?.97:.45); grip('L',.45); base.root.updateMatrixWorld(true); base.skel.update();
    const pos=[],nor=[],col=[],si=[],sw=[],ix=[], B=base.skel.bones.map((b,i)=>new THREE.Matrix4().multiplyMatrices(b.matrixWorld,base.skel.boneInverses[i])), p=V(), n=V(), a=V();
    base.meshes.gym.forEach(m=>{ const g=m.geometry, A=k=>g.attributes[k], o=pos.length/3, k1=A('skinWeight').normalized?1/255:1, kn=A('normal').normalized?1/127:1;
      for(let i=0;i<A('position').count;i++){ p.set(0,0,0); n.set(0,0,0); const w={}; for(let h=0;h<4;h++){ const b=A('skinIndex').array[i*4+h], x=A('skinWeight').array[i*4+h]*k1; if(!x) continue; p.addScaledVector(a.fromBufferAttribute(A('position'),i).applyMatrix4(B[b]),x); n.addScaledVector(a.fromBufferAttribute(A('normal'),i).multiplyScalar(kn).transformDirection(B[b]),x); w[to[b]]=(w[to[b]]||0)+x; }
        n.normalize(); pos.push(p.x,p.y,p.z); nor.push(n.x,n.y,n.z); col.push(A('color').getX(i),A('color').getY(i),A('color').getZ(i)); const e=Object.entries(w); for(let h=0;h<4;h++){ si.push(e[h]?+e[h][0]:0); sw.push(e[h]?e[h][1]:0); } }
      g.index.array.forEach(v=>ix.push(v+o)); });
    const f=(a,k)=>new THREE.Float32BufferAttribute(a,k); return shapes[hand]={position:f(pos,3),normal:f(nor,3),skinIndex:new THREE.Uint8BufferAttribute(si,4),skinWeight:f(sw,4),index:new THREE.BufferAttribute(new Uint16Array(ix),1),col}; }
  function geometry(hand,shirt,cap){ const key=[hand,shirt,cap].join(); if(dyed[key]) return dyed[key]; const s=shape(hand), g=new THREE.BufferGeometry(); ['position','normal','skinIndex','skinWeight'].forEach(k=>g.setAttribute(k,s[k])); g.setIndex(s.index);
    const c=s.col.slice(), dye=(from,to)=>{ if(!to) return; const q=new THREE.Color(to); for(let i=0;i<c.length;i+=3) if(Math.abs(s.col[i]-from.r)+Math.abs(s.col[i+1]-from.g)+Math.abs(s.col[i+2]-from.b)<.004) q.toArray(c,i); }; dye(SHIRT,shirt); dye(HAIR,cap); g.setAttribute('color',new THREE.Float32BufferAttribute(c,3)); return dyed[key]=g; }
  const solid=new THREE.MeshLambertMaterial({vertexColors:true,skinning:true}), pale=new THREE.MeshLambertMaterial({vertexColors:true,skinning:true,transparent:true,opacity:.2,depthWrite:false});
  const ln=n=>-M.joints[n][1], A1=ln('elR'), A2=ln('wrR'), FIST=-M.joints.f2aR[1]*.9, T1=ln('knR'), T2=ln('anR'), hipY=M.joints.pelvis[1], an0=hipY-T1-T2;
  const dims={K,hipY:hipY*K,T1:T1*K,T2:T2*K,ankleH:an0*K,hipX:Math.abs(M.joints.hpL[0])*K,ball:M.joints.toR[2]*K,toeUp:-M.joints.toR[1]*K,ARM:(A1+A2+FIST)*K,height:H,eyeY:(rest.head.y+.075*M.scale)*K};
  const BODY=Object.entries(M.body).map(([n,[m,c]])=>({n,m,c:V(...c)})), e1=V(), e2=V(), e3=V(), q1=Q(), q2=Q(), m4=new THREE.Matrix4();
  function make(o){ o=o||{}; const root=new THREE.Group(), body=new THREE.Group(), J_={}; root.add(body); root.scale.setScalar(K);
    keep.forEach(n=>{ const g=J_[n]=new THREE.Group(); g.position.set(...M.joints[n]); (par(n)?J_[par(n)]:body).add(g); });
    const mesh=new THREE.SkinnedMesh(geometry(o.hand||'run',o.shirt,o.cap),solid); mesh.frustumCulled=false; root.add(mesh); mesh.bind(new THREE.Skeleton(keep.map(n=>J_[n]),inv),new THREE.Matrix4());
    // ひねりを分ける骨と肩甲骨（lib/child.js の helpers と同じ式）
    const sides=[['R',-1],['L',1]], TW=[['shT','sh',.35],['hpT','hp',.5],['frT','fr',.5]], sc={R:V(.5,0,.866),L:V(-.5,0,.866)};
    function helpers(){ sides.forEach(([sd,sx])=>{ TW.forEach(([h,s,k])=>{ const q=J_[s+sd].quaternion; let a=2*Math.atan2(q.y,q.w); a=Math.atan2(Math.sin(a),Math.cos(a)); q1.set(0,Math.sin(-a*(1-k)/2),0,Math.cos(a*(1-k)/2)); J_[h+sd].quaternion.copy(q).multiply(q1); });
      const c=J_['cl'+sd].quaternion; e1.set(0,-1,0).applyQuaternion(J_['sh'+sd].quaternion).applyQuaternion(c); const th=Math.acos(Math.max(-1,Math.min(1,-e1.y)))/D; J_['sc'+sd].quaternion.setFromAxisAngle(sc[sd],sx*Math.max(0,Math.min(10,Math.min(60,Math.max(0,th-25)*.44)-2*Math.atan2(c.z,c.w)/D*sx))*D); }); }
    const up0=root.updateMatrixWorld; root.updateMatrixWorld=function(f){ helpers(); up0.call(root,f); };
    // 2本の骨を目標へのばす（親の座標）。sign −1：ひじ、+1：ひざ。のびきる手前でやわらかく止める
    function solve2(j1,j2,T,P,A,B,sign,soft){ const S=j1.position, d=e1.copy(T).sub(S), R=A+B, raw=d.length(), k0=soft*R, sp=(1-soft)*.95*R, l=Math.max(raw<k0?raw:k0+sp*(1-Math.exp(-(raw-k0)/sp)),Math.abs(A-B)*1.01); d.normalize();
      const ca=Math.max(-1,Math.min(1,(A*A+l*l-B*B)/(2*A*l))), pole=e2.copy(P).addScaledVector(d,-P.dot(d)).normalize(), u=V().copy(d).multiplyScalar(ca).addScaledVector(pole,Math.sqrt(1-ca*ca)), f=V().copy(d).multiplyScalar(l).addScaledVector(u,-A).normalize(), Y=u.clone().negate(), Z=f.clone().addScaledVector(u,-f.dot(u));
      if(Z.lengthSq()<1e-8) Z.copy(pole).multiplyScalar(-sign); Z.normalize(); if(sign>0) Z.negate(); j1.quaternion.setFromRotationMatrix(m4.makeBasis(e3.crossVectors(Y,Z).normalize(),Y,Z)); j2.rotation.set(sign*Math.acos(Math.max(-1,Math.min(1,u.dot(f)))),0,0); }
    // 足首を世界の target へ。足の向き q（世界）。free＝浮いている足（足首は可動域の中にとどめる）。toe＝母指球での曲げ（床についたつま先）
    const pole=V();
    function legIK(sd,target,q,toe,out,free){ const P=J_.pelvis, sx=sd==='R'?-1:1; P.updateWorldMatrix(true,false); pole.set(sx*(out===undefined?.08:out),.1,1).normalize(); solve2(J_['hp'+sd],J_['kn'+sd],P.worldToLocal(e3.copy(target)).clone(),pole.clone(),T1,T2,1,.985); J_['kn'+sd].updateWorldMatrix(true,false); J_['kn'+sd].getWorldQuaternion(q1); J_['an'+sd].quaternion.copy(q1.invert()).multiply(q); if(free){ const e=new THREE.Euler().setFromQuaternion(J_['an'+sd].quaternion,'XYZ'); e.x=Math.max(-25*D,Math.min(45*D,e.x)); J_['an'+sd].quaternion.setFromEuler(e); } J_['to'+sd].rotation.set(-(toe||0),0,0); }
    // にぎった手の中心を世界の target へ（手首はまっすぐ）。鎖骨の上がりも合わせる
    function armIK(sd,target,p){ const sx=sd==='R'?-1:1, cl=J_['cl'+sd]; cl.rotation.set(0,0,0); for(let i=0;i<2;i++){ cl.updateWorldMatrix(true,false); solve2(J_['sh'+sd],J_['el'+sd],cl.worldToLocal(target.clone()),p,A1,A2+FIST,-1,.99); if(!i) girdle(sd); } J_['wr'+sd].rotation.set(0,0,0); }
    function girdle(sd){ const sx=sd==='R'?-1:1, cl=J_['cl'+sd]; e1.set(0,-1,0).applyQuaternion(J_['sh'+sd].quaternion); const th=Math.acos(Math.max(-1,Math.min(1,-e1.y)))/D; cl.rotation.set(0,0,sx*Math.max(0,Math.min(1,(th-30)/150))*28*D); }
    // 顔を世界の点へ向ける（k：向ける割合）。首の根もとと頭の付け根に半分ずつ
    function aimHead(target,k){ J_.chest.updateWorldMatrix(true,false); J_.chest.getWorldQuaternion(q2); J_.neck.getWorldPosition(e1); e1.y+=.12*M.scale*K; const d=target.clone().sub(e1).applyQuaternion(q2.invert()), lim=(v,m)=>Math.max(-m,Math.min(m,v)), y=lim(Math.atan2(d.x,d.z)*k,70*D), x=lim(-Math.atan2(d.y,Math.hypot(d.x,d.z))*k,38*D); J_.neck.rotation.set(x*.55,y*.45,0,'YXZ'); J_.head.rotation.set(x*.45,y*.55,0,'YXZ'); }
    function com(){ root.updateMatrixWorld(true); const c=V(), p=V(); BODY.forEach(b=>c.addScaledVector(J_[b.n].localToWorld(p.copy(b.c)),b.m)); return c; }
    return {root,body,J_,mesh,legIK,armIK,girdle,aimHead,com,setFade:f=>{ mesh.material=f?pale:solid; },dims}; }
  return {make,dims};
}
