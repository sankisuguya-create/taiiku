// 大なわ（longrope）：手本（しっぱいでない筋書き）のくり返し区間で、
//  ① 縄が人の体（半径0.13mの円柱。跳んでいる時は足もと0.15mを除く）に当たらないか
//  ② 人どうしが重ならないか（体の中心の距離 0.30m 未満）
//  ③ 人が瞬間移動しないか（0.01秒で 0.08m を超えて動く＝秒速8mを超える所がない）
// を、場面すべて × 回す速さ 40〜100（5ごと）で測る。止まった縄（引っかかった後）は除く。
// 使い方: node tools/verify/longrope-clearance.js <three.min.jsのパス>   （three.js r128 は npm pack three@0.128.0 で取得）
// 由来：2026-12-13 利用者の指摘「ズレの量を減らして衝突に対応」「速さ80以上でも不備が出ないように」
const { chromium } = require('playwright'); const path = require('path');
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] });
  const p = await b.newPage();
  await p.route('**/three.min.js', (r) => r.fulfill({ path: process.argv[2], contentType: 'text/javascript' }));
  await p.route('**/fonts.googleapis.com/**', (r) => r.abort());
  await p.goto('file://' + path.resolve(__dirname, '../../app/pages/longrope.html')); await p.waitForTimeout(800);
  const r = await p.evaluate(() => {
    const L = window.__longrope, out = [], kinds = ['wait', 'enter', 'cross', 'loop', 'all', 'slow', 'fast', 'shift'];
    for (let bpm = 40; bpm <= 100; bpm += 5) for (const k of kinds) {
      const P = L.plan(k, bpm, false); let rope = 0, pair = 0, warp = 0, worst = 9, first = null, prev = [];
      for (let t = P.T0; t < P.T0 + P.DUR; t += 0.01) {
        const R = L.rope(P, t), ps = [];
        for (let j = 0; j < 8; j++) ps.push(L.person(P, j, t));
        ps.forEach((q, j) => {
          if (!q) return;
          const o0 = prev[j];
          if (o0 && Math.hypot(q.x - o0.x, q.z - o0.z) > 0.08) { warp++; first = first || ['跳び', j, +(t - P.T0).toFixed(2), +Math.hypot(q.x - o0.x, q.z - o0.z).toFixed(2)]; }
          if (!R.stop) {
            const lo = (q.y || 0) + (q.air ? 0.15 : 0.03), hi = (q.y || 0) + 1.30; let m = 9;
            for (let i = 0; i < R.pts.length; i += 3) { const y = R.pts[i + 1]; if (y < lo || y > hi) continue; m = Math.min(m, Math.hypot(R.pts[i] - q.x, R.pts[i + 2] - q.z)); }
            worst = Math.min(worst, m);
            if (m < 0.13) { rope++; first = first || ['縄', j, +(t - P.T0).toFixed(2), +m.toFixed(2)]; }
          }
          for (let i = j + 1; i < ps.length; i++) { const o = ps[i]; if (!o) continue; const d = Math.hypot(o.x - q.x, o.z - q.z); if (d < 0.30) { pair++; first = first || ['人', j, i, +(t - P.T0).toFixed(2), +d.toFixed(2)]; } }
        });
        prev = ps;
      }
      out.push({ bpm, k, rope, pair, warp, worst: +worst.toFixed(3), first });
    }
    return out;
  });
  let bad = 0;
  r.forEach((x) => { if (x.rope || x.pair || x.warp) { bad++; console.log('NG', x.bpm, x.k, '縄:' + x.rope, '人:' + x.pair, '跳び:' + x.warp, JSON.stringify(x.first)); } });
  const near = {}; r.forEach((x) => { near[x.k] = Math.min(near[x.k] ?? 9, x.worst); });
  console.log('縄と体の最小距離（場面ごと・全速度）', JSON.stringify(near));
  console.log(bad ? '不合格 ' + bad + ' 件' : '合格（縄が当たる 0・人の重なり 0・瞬間移動 0）');
  await b.close(); process.exit(bad ? 1 : 0);
})();
