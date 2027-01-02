// 大なわ（longrope）：手本（しっぱいでない筋書き）のくり返し区間で、
//  ① 縄が人の体（半径0.13mの円柱。跳んでいる時は足もと0.15mを除く）に当たらないか
//  ② 人どうしが重ならないか（体の中心の距離 0.30m 未満）
//  ③ 人が瞬間移動しないか（0.01秒で 0.08m を超えて動く＝秒速8mを超える所がない）
// を、場面すべて × 回す速さ 40〜100（5ごと）で測る。止まった縄（引っかかった後）は除く。
// 使い方: node tools/verify/longrope-clearance.js <three.min.jsのパス>   （three.js r128 は npm pack three@0.128.0 で取得）
// 由来：2026-12-13 利用者の指摘「ズレの量を減らして衝突に対応」「速さ80以上でも不備が出ないように」
// ④ ジャンプ練習：ふつうは踏み切り足と同じ足で着地、「反対の足で着地」では反対の足で着地し、空中で反対の足のひざ→着地後に踏み切り足のひざが上がる。
// ⑤ 反対の足で着地：踏み切り足のひざも、ワンテンポ（0.15〜0.45秒）遅れて、反対の足と同じ高さ（股関節からひざまでの高さの差 1.5cm 以内）まで上がる。
//    下ろし始めは着地のほんの少し後（2026-12-13 利用者の指摘「後で上げた方の膝を下ろすタイミングだけをほんの少しだけおくらせて」）。
//    由来：2026-12-13 利用者の指摘「もう一方の足もワンテンポ遅れて膝を同じ高さまで上げる」
// 2027-01-02：人形を子どもの人形に替え、足の置き場所と跳ぶ高さを決め直したので、足が床についているかは person の feet.down で見る。体の動きの検査は longrope-body.js
//    足の加速度の急な振れ（位置の2階差分）が 1000 m/s² 未満（docs/methodology の目安。1000超は引っかかりとして見えた）。由来：2026-12-13 利用者の指摘「踏み切り足と着地足が違うパターンをジャンプ練習の場面でだけ示す」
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
  const hop = await p.evaluate(() => {
    const L = window.__longrope, res = [];
    for (const alt of [false, true]) {
      const P = L.plan('hop', 50, false, alt), X = L.gait(P, 0).cross;
      // 0〜3秒＝右足で踏み切る、3〜6秒＝左足で踏み切る。踏み切りと着地の時刻はページの予定（cross）から取る
      for (const [off, H, c] of [[0, 'R', X[0]], [3, 'L', X[1]]]) {
        const O = H === 'R' ? 'L' : 'R', want = alt ? O : H, other = want === 'R' ? 'L' : 'R', low = L.dims.ankleH;
        const q = L.person(P, 0, c.tLand + 0.05);
        const onGround = q.feet[want].down, otherUp = !q.feet[other].down && q.feet[other].y > low + 0.03;
        // 空中（浮いている時間の2割）は O が高い。反対の足の時は、着地0.08秒後に H が上がっている
        const qa = L.person(P, 0, c.tTake + c.jTot * 0.2), lead = qa.feet[O].y > qa.feet[H].y + 0.05;
        const qb = L.person(P, 0, c.tLand + 0.08), kneeH = !alt || qb.feet[H].y > low + 0.08;
        let maxAcc = 0, at = 0; const dt = 1 / 120;
        for (let t = off + 0.3; t < off + 2.6; t += dt) {
          const a = L.person(P, 0, t - dt), b = L.person(P, 0, t), c = L.person(P, 0, t + dt);
          for (const f of ['L', 'R']) {
            const g = (k) => (a.feet[f][k] - 2 * b.feet[f][k] + c.feet[f][k]) / (dt * dt);
            const m = Math.hypot(g('x'), g('y'), g('z')); if (m > maxAcc) { maxAcc = m; at = +(t - off).toFixed(2); }
          }
        }
        res.push({ alt, H, ok: onGround && otherUp && lead && kneeH && maxAcc < 1000, onGround, otherUp, lead, kneeH, maxAcc: Math.round(maxAcc), at });
      }
    }
    return res;
  });
  const knee = await p.evaluate(() => {
    const L = window.__longrope; L.useEdition('jumper', { step: 2 }); L.setAlt(true); const res = [];
    for (const [off, H, O] of [[0, 'R', 'L'], [3, 'L', 'R']]) {
      let pO = [9, 0], pH = [9, 0];
      for (let t = off + 1.0; t < off + 2.2; t += 0.01) { const k = L.knees(t); if (k['r' + O] < pO[0]) pO = [k['r' + O], t]; if (k['r' + H] < pH[0]) pH = [k['r' + H], t]; }
      // ひざが最も高くなった時刻＝初めて最高の高さから 0.5cm 以内に来た時刻（着地の後もしばらく保つため）
      let tO = null, tH = null;
      for (let t = off + 1.0; t < off + 2.2; t += 0.01) { const k = L.knees(t); if (tO === null && k['r' + O] <= pO[0] + 0.005) tO = t; if (tH === null && k['r' + H] <= pH[0] + 0.005) tH = t; }
      const diff = Math.abs(pO[0] - pH[0]), lag = tH - tO;
      res.push({ H, ok: diff <= 0.015 && lag >= 0.15 && lag <= 0.45, diff: +diff.toFixed(3), lag: +lag.toFixed(2) });
    }
    L.setAlt(false); return res;
  });
  let bad = 0;
  knee.forEach((h) => { console.log('反対の足で着地・ひざ', '踏み切り' + h.H, h.ok ? 'OK' : 'NG', JSON.stringify(h)); if (!h.ok) bad++; });
  hop.forEach((h) => { console.log('ジャンプ練習', h.alt ? '反対の足で着地' : '同じ足で着地', '踏み切り' + h.H, h.ok ? 'OK' : 'NG', JSON.stringify(h)); if (!h.ok) bad++; });
  r.forEach((x) => { if (x.rope || x.pair || x.warp) { bad++; console.log('NG', x.bpm, x.k, '縄:' + x.rope, '人:' + x.pair, '跳び:' + x.warp, JSON.stringify(x.first)); } });
  const near = {}; r.forEach((x) => { near[x.k] = Math.min(near[x.k] ?? 9, x.worst); });
  console.log('縄と体の最小距離（場面ごと・全速度）', JSON.stringify(near));
  console.log(bad ? '不合格 ' + bad + ' 件' : '合格（縄が当たる 0・人の重なり 0・瞬間移動 0）');
  await b.close(); process.exit(bad ? 1 : 0);
})();
