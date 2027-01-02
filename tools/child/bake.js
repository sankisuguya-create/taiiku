// 比較ページ用の動きのデータを作る。子どもの人形＝tools/child/solve.py が力学から解いた動き（models/child9/solved/*.json）、
// 前の人形＝2026年末まで公開していたページ（組み込み前の app/src/*.html）の動きを写して固定したもの（models/child9/now.json。比べるための対照で、正しい動きの見本ではない）。ページが新しい人形に替わったので、もう書き出し直せない。
// 使い方: node tools/child/bake.js  → models/child9/motions.js
const fs=require('fs'), path=require('path');
const R=path.resolve(__dirname,'../..');
const CLIPS=[{id:'zenten',name:'前転'},{id:'koten',name:'後転'},{id:'sokuten',name:'側転'},{id:'jump',name:'その場ジャンプ'},{id:'nawa',name:'縄跳び（前とび）'},{id:'kakeashi',name:'駆け足跳び'},{id:'nijuu',name:'二重跳び'},{id:'sanjuu',name:'三重跳び'},{id:'kaikyaku',name:'開脚跳び'},{id:'kakaekomi',name:'かかえ込み跳び'},{id:'daijou',name:'台上前転'}];
const rd=f=>fs.readFileSync(path.join(R,f),'utf8');
const enc=(a,k)=>Buffer.from(new Int16Array(a.map(x=>Math.round(x*k))).buffer).toString('base64');
function solved(id){ const c=JSON.parse(rd(`models/child9/solved/${id}.json`)), ps=c.p.every(v=>Math.abs(v)<3.99)?8192:4096; /* 位置の刻み：±4m に収まらない技（助走つき）は粗くして±8m まで */ if(!c.p.every(v=>Math.abs(v)*ps<32767)) throw Error(id+'：位置が表せる範囲を超えた'); return {n:c.n,dur:c.dur,fps:c.fps,floor:0,names:c.names,q:enc(c.q,32767),p:enc(c.p,ps),ps,cop:c.cop,F:c.F,scene:c.scene,rope:c.rope}; }
const now=JSON.parse(rd('models/child9/now.json')), out={fps:30,clips:{}};
CLIPS.forEach(c=>{ out.clips[c.id]={name:c.name,now:now[c.id]||null,child:solved(c.id)}; });
fs.writeFileSync(path.join(R,'models/child9/motions.js'),'// 生成物：tools/child/bake.js で作る。直接直さない\nwindow.CHILD9_MOTION='+JSON.stringify(out)+';\n');
