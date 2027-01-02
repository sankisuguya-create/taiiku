// 利用者（先生）の指摘を検査として残す。直した所が後の修正で崩れていないかを、ページを開いて毎回測る。
// 使い方: node tools/verify/coach.js [three.min.jsのパス]   （リポジトリの一番上で。app/pages/*.html を測る）
// 項目を足す時：利用者の指摘のうち数値で測れるものを CHECKS に1行足す（由来に、いつ・何と言われたかを書く）。
// 測れない指摘（「不自然」など）は足さない。足した項目は、その時点で通る値にする（今を基準に後戻りを止める）。
const { chromium } = require('playwright'); const fs = require('fs'); const path = require('path');
const ROOT = path.resolve(__dirname, '..', '..'), THREE = process.argv[2];

// 測る量：ページの中で計算して返す（m・度）。t は時刻、M は window.__motion
const MEASURE = String.raw`
(function(){
const M=window.__motion, J=M.J, D=180/Math.PI, V=()=>new THREE.Vector3();
const wp=n=>J[n].getWorldPosition(V());
// 体の表面の点：子どもの人形は1枚の皮膚なので、いちばん強くつく関節が names に入る点を、曲がった後の位置で測る。点が1つも無ければ「測れない」にする（測れていないのに通るのを防ぐ）
let root=J.pelvis; while(root.parent&&!root.parent.isScene) root=root.parent;
const cache={};
function surf(names){ const key=names.join(), L=cache[key]=cache[key]||(()=>{ const r=[]; root.traverse(o=>{ if(!o.isSkinnedMesh||!o.visible) return; const B=names.map(n=>o.skeleton.bones.indexOf(J[n])), si=o.geometry.attributes.skinIndex, sw=o.geometry.attributes.skinWeight; for(let i=0;i<si.count;i++){ let b=0; for(let k=1;k<4;k++) if(sw.array[i*4+k]>sw.array[i*4+b]) b=k; if(B.includes(si.array[i*4+b])) r.push([o,i]); } }); return r; })();
  root.updateMatrixWorld(true); return L.map(([o,i])=>{ const v=V().fromBufferAttribute(o.geometry.attributes.position,i); o.boneTransform(i,v); return v.applyMatrix4(o.matrixWorld); }); }
const lowY=names=>{const P=surf(names); return P.length?Math.min(...P.map(v=>v.y)):undefined;};
function ropeGap(R,names){let mn=9;const pts=[],n3=R.length/3;for(let n=0;n<n3-1;n++)for(let s=0;s<4;s++){const u=s/4;pts.push([R[n*3]+(R[n*3+3]-R[n*3])*u,R[n*3+1]+(R[n*3+4]-R[n*3+1])*u,R[n*3+2]+(R[n*3+5]-R[n*3+2])*u]);}
  const P=surf(names); if(!P.length) return undefined; for(const v of P) for(const q of pts){const d=Math.hypot(q[0]-v.x,q[1]-v.y,q[2]-v.z);if(d<mn)mn=d;} return mn-0.003;} // 縄の太さの半分を引く
function segd(a,b,c,d){let mn=9;for(let i=0;i<=16;i++){const p=a.clone().lerp(b,i/16);for(let j=0;j<=16;j++)mn=Math.min(mn,p.distanceTo(c.clone().lerp(d,j/16)));}return mn;}
window.__coach=function(page,tech){
  const dur=(M.info?M.info().P:M.DUR), N=60, out={};
  const mx=(k,v)=>{if(v===undefined)return;if(out[k]===undefined||v>out[k])out[k]=v;}, mn=(k,v)=>{if(v===undefined)return;if(out[k]===undefined||v<out[k])out[k]=v;};
  const elR=[];
  for(let i=0;i<N;i++){const t=dur*i/N; M.setPose(t);
    if(page==='jumprope'){
      const R=M.rope(t);
      mn('縄と足',ropeGap(R,['anL','anR','toL','toR'])); mn('縄と頭',ropeGap(R,['head','neck'])); mn('縄と胴',ropeGap(R,['pelvis','spine','spine2','chest']));
      ['R','L'].forEach(sd=>{const e=new THREE.Euler().setFromQuaternion(J['wr'+sd].quaternion,'YXZ'); mx('手首の曲げ',Math.max(Math.abs(e.x),Math.abs(e.z))*D);});
      const e=Math.abs(J.elR.rotation.x*D); elR.push(e);
      if(tech!=='kousa'&&tech!=='aya'){ const n=new THREE.Vector3(0,0,1).transformDirection(J.frR.matrixWorld); mn('前腕の内側が正中線を向く',n.x); mn('前腕の内側の上向き',n.y);
        const sp=wp('spine2'); mx('ひじと胴の中心の左右',Math.abs(wp('elR').x-sp.x)); }
      if(tech==='kousa'){ mn('交差：右手首が左より上',wp('wrR').y-wp('wrL').y); mn('交差：前腕どうし',segd(wp('elR'),wp('wrR'),wp('elL'),wp('wrL'))-0.055); }
      if(tech==='kake'||tech==='kick'){ const x=M.J.head.getWorldPosition(V()).x; mx('頭の左右（右へ）',x); mn('頭の左右（左へ）',x); }
      if(tech==='kick'){ const u=(t%(dur/4))/(dur/4), k=Math.floor(t/(dur/4))%4;
        if(k===1&&u>0.35&&u<0.7){ /* 蹴り出して伸ばしている間（振り出しの途中と、引き戻し始めは除く） */ mx('キック：ひざの曲げ',Math.abs(J.knL.rotation.x*D)); mn('キック：蹴る足の高さ',lowY(['anL','toL'])); }
        mx('胴の前傾',J.spine.rotation.x*D); mn('胴の反り',J.spine.rotation.x*D); }
      if(tech==='mae'){ mx('前回し：腰の上がり',wp('pelvis').y); mn('前回し：腰の下がり',wp('pelvis').y); }
    }
    if(page==='vault'&&tech==='daijou'){ mx('台上前転：腰の前後',wp('pelvis').x); }
  }
  if(elR.length&&tech!=='kousa'&&tech!=='aya'){ out['ひじの曲げ（最小）']=Math.min(...elR); out['ひじの曲げの幅']=Math.max(...elR)-Math.min(...elR); }
  if(out['頭の左右（右へ）']!==undefined){ out['頭の左右の揺れ']=out['頭の左右（右へ）']-out['頭の左右（左へ）']; delete out['頭の左右（右へ）']; delete out['頭の左右（左へ）']; }
  if(out['胴の前傾']!==undefined){ out['胴の前後の動き']=out['胴の前傾']-out['胴の反り']; delete out['胴の前傾']; delete out['胴の反り']; }
  if(out['前回し：腰の上がり']!==undefined){ out['前回し：跳ぶ高さ（腰の上下）']=out['前回し：腰の上がり']-out['前回し：腰の下がり']; delete out['前回し：腰の上がり']; delete out['前回し：腰の下がり']; }
  if(M.WP&&M.HG&&tech!=='kousa'&&tech!=='aya'){ // 付け根（縄の出る端）の向き：手がある側の外へ
    M.setPose(0); const d=M.HG.R.DL.clone().transformDirection(J.wrR.matrixWorld); out['付け根が外を向く']=Math.sign(wp('wrR').x)*d.x; /* 右手は x が負の側。付け根の x も負なら外向き */ }
  return out;
};
})();`;

// 項目：[ページ, 技, 量, 'min'|'max', 値, 由来]
const ROPE = ['mae', 'kake', 'kick', 'kousa', 'aya', 'niju', 'sanju'];
const CHECKS = [
  ...ROPE.map(t => ['jumprope', t, '縄と足', 'min', 0.0, '縄が体を通り抜けない（2026-11-23）']),
  ...ROPE.map(t => ['jumprope', t, '縄と頭', 'min', 0.0, '同上']),
  ...ROPE.map(t => ['jumprope', t, '縄と胴', 'min', 0.0, '同上']),
  ...ROPE.map(t => ['jumprope', t, '手首の曲げ', 'max', 30, '「手首が反りすぎだ」（2026-11-23）→ 前腕を基準に、手首の曲げは小さく']),
  ...['mae', 'kake', 'kick', 'niju', 'sanju'].map(t => ['jumprope', t, '前腕の内側が正中線を向く', 'min', 0.5, '「前腕白色部分は正中線向きやや上向き」（2026-11-23）']),
  ...['mae', 'kake', 'kick', 'niju', 'sanju'].map(t => ['jumprope', t, '前腕の内側の上向き', 'min', -0.15, '同上（下を向かない）']),
  ...['mae', 'kake', 'kick', 'niju', 'sanju'].map(t => ['jumprope', t, 'ひじの曲げ（最小）', 'min', 60, '「肘の曲げ伸ばしが目立つ」（2026-11-23）→ 腕を伸ばしきらない']),
  ...['mae', 'kake', 'kick', 'niju', 'sanju'].map(t => ['jumprope', t, 'ひじの曲げの幅', 'max', 25, '同上']),
  ...['mae', 'kake', 'kick', 'niju', 'sanju'].map(t => ['jumprope', t, 'ひじと胴の中心の左右', 'max', 0.24, '「わきはせばめる」「もっとわきを閉じて」（2026-11-23）']),
  ...['mae', 'kake', 'kick', 'niju', 'sanju'].map(t => ['jumprope', t, '付け根が外を向く', 'min', 0.0, '「付け根はやや外側を向く（縄が体にあたらないように）」（2026-11-23）']),
  ['jumprope', 'kousa', '交差：右手首が左より上', 'min', 0.05, '「右腕が上のパターンで」（2026-11-23）'],
  ['jumprope', 'kousa', '交差：前腕どうし', 'min', 0.0, '交差した腕どうしが重ならない'],
  ['jumprope', 'kake', '頭の左右の揺れ', 'min', 0.03, '「重心移動による頭部のわずかな左右ゆれ」（2026-11-23）'],
  ['jumprope', 'kake', '頭の左右の揺れ', 'max', 0.08, '同上（わずかに）'],
  ['jumprope', 'kick', '頭の左右の揺れ', 'min', 0.03, '同上'],
  ['jumprope', 'kick', '頭の左右の揺れ', 'max', 0.08, '同上'],
  ['jumprope', 'kick', 'キック：ひざの曲げ', 'max', 12, '「キック時は膝を伸ばす」（2026-11-23）'],
  ['jumprope', 'kick', 'キック：蹴る足の高さ', 'min', 0.05, '「前に出す足は地面につけない」（2026-11-23）'],
  ['jumprope', 'kick', '胴の前後の動き', 'min', 2, '「キック前にやや反る、キック時にやや前に折れる」（2026-11-23）'],
  ['jumprope', 'kick', '胴の前後の動き', 'max', 8, '「胴体の反りと曲げはもっと小さく」（2026-11-23。腰の関節で測る。胴全体の約35%）'],
  ['jumprope', 'mae', '前回し：跳ぶ高さ（腰の上下）', 'max', 0.16, '前回しの練習動画：かかとを上げたまま低く跳ぶ（2026-12-03。床で沈む分を含む腰の上下）'],
  ['vault', 'daijou', '台上前転：腰の前後', 'min', 0.85, '「お尻が台からはみ出すくらいの移動幅」（2026-11-21。跳び箱の奥の端 x=0.8）'],
];

(async () => {
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] });
  const fails = [], rows = [];
  const pages = [...new Set(CHECKS.map(c => c[0]))];
  for (const page of pages) {
    const p = await b.newPage();
    if (THREE) await p.route('**/three.min.js', r => r.fulfill({ path: path.resolve(THREE), contentType: 'text/javascript' }));
    p.on('pageerror', e => fails.push(page + ' ページのエラー: ' + e.message));
    await p.setContent('<!doctype html><meta charset=utf-8><body>' + fs.readFileSync(path.join(ROOT, 'app', 'pages', page + '.html'), 'utf8'), { waitUntil: 'networkidle' });
    await p.waitForTimeout(800); await p.evaluate(MEASURE);
    for (const tech of [...new Set(CHECKS.filter(c => c[0] === page).map(c => c[1]))]) {
      await p.evaluate(t => { const b = document.getElementById('tech-' + t); if (b) b.click(); }, tech);
      await p.waitForTimeout(300);
      await p.waitForFunction(() => { const b = document.getElementById('busy'); return !b || b.style.display === 'none' || b.style.display === ''; }, null, { timeout: 30000 });
      await p.waitForTimeout(300);
      const m = await p.evaluate(([pg, t]) => window.__coach(pg, t), [page, tech]);
      for (const [, , key, how, val, why] of CHECKS.filter(c => c[0] === page && c[1] === tech)) {
        const v = m[key], ok = v !== undefined && (how === 'min' ? v >= val : v <= val);
        const show = v === undefined ? '測れない' : (Math.abs(v) < 1 ? v.toFixed(3) : v.toFixed(1));
        rows.push(`${ok ? 'ok ' : 'NG '} ${page}/${tech} ${key} ${show}（${how === 'min' ? '≧' : '≦'}${val}）`);
        if (!ok) fails.push(`${page}/${tech} ${key} = ${show}（${how === 'min' ? '≧' : '≦'}${val}）… 由来：${why}`);
      }
    }
    await p.close();
  }
  await b.close();
  console.log(rows.join('\n'));
  console.log(fails.length ? '\n■ 崩れた項目\n' + fails.join('\n') : `\n■ ${rows.length} 項目すべて通過`);
  process.exit(fails.length ? 1 : 0);
})();
