// 大なわ（longrope）：くり返し区間で（①は40〜100回、⑦は50回）、縄が待つ子・通り抜ける子の体（半径0.15mの円柱）に当たらないかを測る。使い方: node tools/verify/longrope-clearance.js <three.min.jsのパス>
const {chromium}=require('playwright');const path=require('path');
(async()=>{const b=await chromium.launch();const p=await b.newPage();
await p.route('**/three.min.js',r=>r.fulfill({path:process.argv[2],contentType:'text/javascript'}));await p.route('**/fonts.googleapis.com/**',r=>r.abort());
await p.goto('file://'+path.resolve('/home/user/taiiku/app/pages/longrope.html'));await p.waitForTimeout(1000);
const r=await p.evaluate(()=>{const out=[];for(const bpm of [40,50,60,70,80,90,100]){const sc='timing',k=bpm;__motion.useTech(sc);__motion.setBPM(bpm);const P=__motion.plan();
 for(let t=P.T0;t<P.T0+P.DUR;t+=0.01){const R=__motion.rope(t);for(let j=0;j<8;j++){const q=__motion.person(j,t);if(!q||q.caught)continue;
  // 体：半径0.15の円柱、高さ y..y+1.45（足元は跳んでいる時、すねをたたむので0.12〜）
  const lo=(q.y||0)+(q.air?0.15:0.03), hi=(q.y||0)+1.45;let m=9;for(let i=0;i<R.length;i+=3){const y=R[i+1];if(y<lo||y>hi)continue;const d=Math.hypot(R[i]-q.x,R[i+2]-q.z);if(d<m)m=d;}
  if(m<0.15) out.push([sc,k,j,+t.toFixed(2),+m.toFixed(2),q.air?'air':'',+q.x.toFixed(2),+q.z.toFixed(2)]);}}}
 for(const bpm of [40,50,60,70,80,90,100]){__motion.useTech('mix');__motion.setBPM(bpm);const P=__motion.plan();for(let t=P.T0;t<P.T0+P.DUR;t+=0.01){const R=__motion.rope(t);for(let j=0;j<8;j++){const q=__motion.person(j,t);if(!q||q.caught)continue;const lo=(q.y||0)+(q.air?0.15:0.03), hi=(q.y||0)+1.45;let m=9;for(let i=0;i<R.length;i+=3){const y=R[i+1];if(y<lo||y>hi)continue;const d=Math.hypot(R[i]-q.x,R[i+2]-q.z);if(d<m)m=d;}if(m<0.15) out.push(['mix',bpm,j,+t.toFixed(2),+m.toFixed(2),q.air?'air':'',+q.x.toFixed(2),+q.z.toFixed(2)]);}}}
 return out;});
const agg={};r.forEach(x=>{const key=x[0]+x[1]+' j'+x[2];agg[key]=agg[key]||[];agg[key].push(x[3]+'@'+x[6]+','+x[7]+x[5]);});
for(const k in agg) console.log(k,agg[k].length,agg[k].slice(0,4).join(' '));console.log('violations',r.length);await b.close();})();
