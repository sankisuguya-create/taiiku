// 力学から解いた動き（models/child9/clips/<ページ>.js。作り方は tools/child/clips.py）を、子どもの人形に着せる。lib/child.js・lib/childprops.js の後に読む。
// childClips(THREE, 人形, データ, {yaw, at:[x,y,z]}) → {has, use(技), rest(), pose(時刻), look(時刻), dur, loop, props}
// データの進む向きは +Z。yaw でページの向き（マット・跳び箱は +X ＝ π/2）に回し、at だけずらして置く
function childClips(THREE, fig, DATA, opt){
  opt=opt||{}; const yaw=opt.yaw||0, at=opt.at||[0,0,0], J=Object.assign({},fig.J_), V=THREE.Vector3;
  ['R','L'].forEach(s=>{ const F=fig.fingers[s]; J['f0a'+s]=F.thumb.tb; J['f0b'+s]=F.thumb.tj; F.forEach((f,i)=>{ J[`f${i+1}a${s}`]=f.base; J[`f${i+1}b${s}`]=f.j2; }); });
  const first=Object.keys(J).map(n=>[J[n],J[n].quaternion.clone()]), body=fig.body, body0=[body.position.clone(),body.quaternion.clone()], turn=new THREE.Quaternion().setFromAxisAngle(new V(0,1,0),yaw), up=new V(0,1,0);
  const props=childProps(THREE,fig,J); props.group.rotation.y=yaw; props.group.position.set(...at); props.show(null);
  const num=(s,k)=>{ const b=atob(s), u=new Uint8Array(b.length); for(let i=0;i<b.length;i++) u[i]=b.charCodeAt(i); return Float32Array.from(new Int16Array(u.buffer),x=>x/k); };
  let c=null, H=null; const ready={}, q=[0,0,0,0];
  const api={props,has:id=>!!DATA[id],dur:0,loop:false,J,
    rest(){ c=null; first.forEach(([o,r])=>o.quaternion.copy(r)); body.position.copy(body0[0]); body.quaternion.copy(body0[1]); props.show(null); },
    use(id){ const d=DATA[id]; c=ready[id]=ready[id]||Object.assign({},d,{q:num(d.q,32767),p:num(d.p,4096)}); api.dur=c.dur; api.loop=!!c.loop;
      Object.entries(c.still).forEach(([n,v])=>J[n].quaternion.fromArray(v).normalize()); props.show(Object.assign({},c,{fps:c.sfps||60})); },
    pose(t){ const n=c.n, m=c.names.length+1, x=c.loop?(((t%c.dur)+c.dur)%c.dur)*c.fps:Math.max(0,Math.min(n-1.0001,t*c.fps)), i=Math.floor(x), u=x-i, a=k=>c.loop?((k%n)+n)%n:Math.max(0,Math.min(n-1,k));
      const I=[a(i-1),a(i),a(i+1),a(i+2)], W=[.5*(-u+2*u*u-u*u*u),.5*(2-5*u*u+3*u*u*u),.5*(u+4*u*u-3*u*u*u),.5*(-u*u+u*u*u)];   // 前後4枚を通る曲線
      for(let j=0;j<m;j++){ const b=(I[1]*m+j)*4; q[0]=q[1]=q[2]=q[3]=0; for(let k=0;k<4;k++){ const o=(I[k]*m+j)*4, s=c.q[o]*c.q[b]+c.q[o+1]*c.q[b+1]+c.q[o+2]*c.q[b+2]+c.q[o+3]*c.q[b+3]<0?-W[k]:W[k]; for(let h=0;h<4;h++) q[h]+=c.q[o+h]*s; }
        (j<m-1?J[c.names[j]]:body).quaternion.fromArray(q).normalize(); }
      const p=h=>I.reduce((s,k,w)=>s+c.p[k*3+h]*W[w],0); body.position.set(p(0),p(1),p(2)).applyAxisAngle(up,yaw); body.position.x+=at[0]; body.position.y+=at[1]; body.position.z+=at[2];
      body.quaternion.premultiply(turn); fig.root.updateMatrixWorld(true); props.update(c.loop?((t%c.dur)+c.dur)%c.dur:t); },
    // その時刻に見ている点（跳び箱だけ。ほかは null＝顔の向き）
    look(t){ if(!c.look) return null; const n=c.look.length/3, x=Math.max(0,Math.min(n-1.0001,t*c.fps)), i=Math.floor(x), u=x-i, g=h=>c.look[i*3+h]*(1-u)+c.look[i*3+3+h]*u; return new V(g(0),g(1),g(2)).applyAxisAngle(up,yaw).add(new V(...at)); }};
  return api;
}
