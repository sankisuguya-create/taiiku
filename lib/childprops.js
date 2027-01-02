// 子どもの人形の道具：なわ・跳び箱・踏切板。寸法は実物の m で書き、人形の大きさ（scale 倍）に合わせて置く。docs/child-model.md
// childProps(THREE, 人形, 関節の表) → {group, show(技のデータ), update(時刻)}。技のデータの scene / rope は tools/child/tasks.py から来る
function childProps(THREE, fig, J){
  const k=fig.G0/9.8, G=new THREE.Group(), V=(x,y,z)=>new THREE.Vector3(x,y,z), lam=c=>new THREE.MeshLambertMaterial({color:c,side:THREE.DoubleSide});
  const set=new THREE.Group(), jump=new THREE.Group(); G.add(set,jump); let sc=null, rp=null, key='', fps=60;
  // ---- 跳び箱・踏切板 ----
  function build(s){ while(set.children.length) set.remove(set.children[0]); bd=null; if(!s) return;
    const tri=(pts,m)=>{ const g=new THREE.BufferGeometry(); g.setAttribute('position',new THREE.Float32BufferAttribute(pts.flatMap(p=>[p[0]*k,p[1]*k,p[2]*k]),3)); g.computeVertexNormals(); set.add(new THREE.Mesh(g,m)); };
    const quad=(a,b,c,d)=>[a,b,c,a,c,d];
    if(s.box){ const [z0,z1,w,H]=s.box, cap=.10, f=.10, e=.06, hb=H-cap, zc=(z0+z1)/2, L=(z1-z0)/2;   // 上の面は力学で使う寸法。下ほど左右へ広い台形
      const at=(y,sx,sz)=>{ const u=1-y/hb; return [sx*(w+f*u),y,zc+sz*(L+e*u)]; }, c=[[-1,-1],[1,-1],[1,1],[-1,1]];
      tri(c.flatMap((a,i)=>{ const b=c[(i+1)%4]; return quad(at(0,...a),at(0,...b),at(hb,...b),at(hb,...a)); }),lam('#c8955a'));
      const t=new THREE.Mesh(new THREE.BoxGeometry(2*w*k,cap*k,2*L*k),lam('#f2efe6')); t.position.set(0,(H-cap/2)*k,zc*k); set.add(t);
      const N=Math.max(2,Math.round(hb/.13)), ln=new THREE.LineBasicMaterial({color:0x7a4c20});
      for(let i=1;i<N;i++){ const p=c.concat([c[0]]).map(a=>{ const q=at(hb*i/N,a[0]*1.006,a[1]*1.003); return V(q[0]*k,q[1]*k,q[2]*k); }); set.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(p),ln)); } }
    if(s.board) buildBoard(s.board,lam); }
  // ---- ロイター板：床に付く低い側の端を軸に、上の板がたわむ。下の曲がった板ばねがつぶれて、押し返す ----
  // s.bend＝コマごとの、高い側の端の下がり（m）。tools/child/solve.py が足の力とばねの強さから出す
  let bd=null;
  function buildBoard([a,b,h0,h1,w],lam){ const L=b-a, top=new THREE.Group(), th=.022, n=14; top.position.set(0,h0*k,a*k);
    const slab=(y,t,c,z0,z1,ww)=>{ const m=new THREE.Mesh(new THREE.BoxGeometry(2*ww*k,t*k,(z1-z0)*k),lam(c)); m.position.set(0,y*k,(z0+z1)/2*k); return m; };
    top.add(slab(-.004,.008,'#4a6280',0,L,w),slab(-.008-(th-.008)/2,th-.008,'#c8955a',0,L,w)); set.add(top);
    const base=slab(.010,.014,'#b07f48',a+.02,b-.06,w*.92); set.add(base);
    const strips=[-1,1].map(x=>{ const g=new THREE.BufferGeometry(); g.setAttribute('position',new THREE.BufferAttribute(new Float32Array((n+1)*2*3),3)); const ix=[]; for(let i=0;i<n;i++) ix.push(2*i,2*i+1,2*i+2,2*i+1,2*i+3,2*i+2); g.setIndex(ix); const m=new THREE.Mesh(g,lam('#8a5a2c')); m.frustumCulled=false; set.add(m); return {g,x}; });
    bd={L,h0,h1,a,top,strips,n,w,th}; bendTo(0); }
  function bendTo(d){ const {L,h0,h1,a,top,strips,n,w,th}=bd, e=(h1-h0-d)/L; top.rotation.x=-Math.atan(e);
    const P0=[.20*L,.018],P3=[.86*L,h0+e*.86*L-th], P1=[.62*L,.016],P2=[.98*L,(P3[1]+.018)/2];   // 板ばね：床の板の手前から出て、先で上の板を支える S 字の曲がり
    strips.forEach(({g,x})=>{ const p=g.attributes.position; for(let i=0;i<=n;i++){ const u=i/n,v=1-u,c=[v*v*v,3*v*v*u,3*v*u*u,u*u*u], z=a+c[0]*P0[0]+c[1]*P1[0]+c[2]*P2[0]+c[3]*P3[0], y=c[0]*P0[1]+c[1]*P1[1]+c[2]*P2[1]+c[3]*P3[1];
      p.setXYZ(2*i,(x*w*.5-.07)*k,y*k,z*k); p.setXYZ(2*i+1,(x*w*.5+.07)*k,y*k,z*k); } p.needsUpdate=true; g.computeVertexNormals(); }); }
  // ---- なわ：持ち手の先を結ぶ線のまわりを回る輪。形は決めて描く（なわの物理計算はしない） ----
  const N=56, M=6, rad=.0045*k, pos=new Float32Array((N+1)*M*3), ix=[]; for(let i=0;i<N;i++) for(let j=0;j<M;j++){ const a=i*M+j,b=i*M+(j+1)%M; ix.push(a,b,a+M,b,b+M,a+M); }
  const geo=new THREE.BufferGeometry(); geo.setAttribute('position',new THREE.BufferAttribute(pos,3)); geo.setIndex(ix); const rope=new THREE.Mesh(geo,new THREE.MeshLambertMaterial({color:'#c2255c',side:THREE.DoubleSide})); rope.frustumCulled=false; jump.add(rope);
  const grips={}; ['R','L'].forEach(s=>{ const g=new THREE.Mesh(new THREE.CylinderGeometry(.0095*k,.0085*k,.14*k,12),lam('#f2c230')); grips[s]=g; jump.add(g); });
  const up=V(0,1,0), q=new THREE.Quaternion(), pts=Array.from({length:N+1},()=>V(0,0,0)), tip={R:V(0,0,0),L:V(0,0,0)};
  // 持ち手は、曲げた指の内側を指とほぼ直角に通る。なわの出る端は親指の側・指の先の側
  function hold(s){ const sx=s==='R'?-1:1, w=J['wr'+s], palm=-J['f2a'+s].position.y, c=V(0,-palm*.90,.0185*k), d=V(sx*.96,-.24,.10).normalize(); return {w,c,d}; }
  function grip(s,out){ const h=hold(s); out.copy(h.d).multiplyScalar(.085*k).add(h.c); return h.w.localToWorld(out); }
  function place(s){ const h=hold(s), g=grips[s]; h.w.getWorldQuaternion(q); const d=h.d.clone().applyQuaternion(q); g.position.copy(h.w.localToWorld(h.c.clone().addScaledVector(h.d,.015*k))); g.quaternion.setFromUnitVectors(up,d); }
  const t1=V(0,0,0),t2=V(0,0,0),t3=V(0,0,0);
  function ropeAt(t){ ['R','L'].forEach(s=>{ place(s); grip(s,tip[s]); }); const th=2*Math.PI*(t-rp.tb)/rp.P+(rp.warp?rp.warp[0]*Math.sin(2*Math.PI*(t-rp.warp[1])/rp.warp[2]):0);   // warp＝二重跳び：空中で速く、床の上で遅く回る（ずれ rad, 空中の真ん中の時刻, 1回の時間）
    const h0=.015*k;
    for(let i=0;i<=N;i++){ const u=-1+2*i/N, a=Math.abs(u), e=Math.sign(u)*(1-Math.pow(1-a,1.7)), r=Math.pow(Math.max(0,1-Math.pow(Math.abs(e),3.2)),1/2.2), f=th+.45*(1-r), R=rp.R*k*r, p=pts[i];
      p.copy(tip.R).lerp(tip.L,(e+1)/2); p.x+=Math.sign(u)*rp.out*k*Math.sin(Math.PI*Math.min(1,r))*Math.min(1,a*1.5); p.y-=R*Math.cos(f); p.z-=R*Math.sin(f);
      const yr=p.y, d=yr-rad; if(d<h0){ if(d<=-h0) p.y=rad; else { const s=(d+h0)/(2*h0); p.y=rad+h0*s*s; } const ov=Math.max(0,rad+.004*k-yr); p.z-=.45*ov; } }
    return pts; }
  function tube(){ for(let i=0;i<=N;i++){ t1.copy(pts[Math.min(N,i+1)]).sub(pts[Math.max(0,i-1)]).normalize(); t2.set(0,0,1); if(Math.abs(t1.z)>.9) t2.set(0,1,0); t2.cross(t1).normalize(); t3.crossVectors(t1,t2);
      for(let j=0;j<M;j++){ const a=j/M*2*Math.PI, o=(i*M+j)*3, c=Math.cos(a)*rad, s=Math.sin(a)*rad; pos[o]=pts[i].x+t2.x*c+t3.x*s; pos[o+1]=pts[i].y+t2.y*c+t3.y*s; pos[o+2]=pts[i].z+t2.z*c+t3.z*s; } }
    geo.attributes.position.needsUpdate=true; geo.computeVertexNormals(); }
  return {group:G, ropeAt,
    show(c){ const s=c&&c.scene||null, K=s?JSON.stringify([s.box,s.board]):''; fps=c&&c.fps||60; if(K!==key){ key=K; build(s); } sc=s; rp=c&&c.rope||null; set.visible=!!sc; jump.visible=!!rp; },
    update(t){ if(bd&&sc&&sc.bend){ const f=Math.max(0,Math.min(sc.bend.length-1,t*fps)), i=Math.floor(f), j=Math.min(sc.bend.length-1,i+1); bendTo(sc.bend[i]+(sc.bend[j]-sc.bend[i])*(f-i)); } if(rp){ ropeAt(t); tube(); } }};
}
