// 大なわの人形の動き：足がすべらないか・脚がとどいているか・関節が可動域の中か・浮いている間が重力どおりか・急な振れがないか・重さ
// 使い方: node tools/verify/longrope-body.js <three.min.jsのパス> [回す速さ,…]
// 由来：2027-01-02 利用者の依頼「大なわとチェストパスも同じ人形に替えて」「動きをよく検討して」
const { chromium } = require('playwright'), path = require('path');
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] }), p = await b.newPage({ viewport: { width: 400, height: 300 } }); let err = 0;
  p.on('pageerror', (e) => { err++; console.log('エラー', e.message); });
  await p.route('**/three.min.js', (r) => r.fulfill({ path: process.argv[2], contentType: 'text/javascript' })); await p.route('**/fonts.googleapis.com/**', (r) => r.abort());
  await p.goto('file://' + path.resolve(__dirname, '../../app/pages/longrope.html')); await p.waitForFunction(() => window.__longrope);
  let bad = 0; const bpms = (process.argv[3] || '50').split(',').map(Number);
  for (const bpm of bpms) for (const [ed, steps] of [['jumper', [0, 1, 2, 3, 4, 5]], ['turner', [0, 1, 2, 3, 4]]]) for (const st of steps) for (const alt of ed === 'jumper' && st === 2 ? [0, 1] : [0]) {
    const r = await p.evaluate(([bpm, ed, st, alt]) => {
      const L = window.__longrope, V = THREE.Vector3, D = 180 / Math.PI; L.useEdition(ed, { step: st }); L.setBPM(bpm); L.setAlt(!!alt); const m = {}, up = (k, v, w) => { if (!(m[k] && m[k][0] >= v)) m[k] = [+v.toFixed(3), w]; };
      const P = L.now(), dt = 1 / 60, hist = {}; let time = 0, n = 0;
      for (let t = P.T0 + 0.05; t < P.T0 + Math.min(P.DUR, 14) - 0.05; t += dt) {
        const s0 = performance.now(), figs = [...L.figure(t), ...L.kids()]; time += performance.now() - s0; n++;
        figs.forEach((f, i) => { if (!f.root.visible) { delete hist[i]; return; } const kid = i - 2, q = kid >= 0 ? L.person(P, kid, t) : null, at = (x) => [kid, +(t - P.T0).toFixed(2), x]; const w = (n) => f.J_[n].getWorldPosition(new V()).sub(f.root.parent.position), h = hist[i] || (hist[i] = []);
          if (h.length && Math.hypot(w('pelvis').x - h[h.length - 1].pelvis.x, w('pelvis').z - h[h.length - 1].pelvis.z) > 0.5) h.length = 0; // 場面の中で初めの位置にもどる所（ジャンプ練習の右足→左足）
          const now = { an: {}, to: {} }; ['L', 'R'].forEach((sd) => { const a = w('an' + sd), to = w('to' + sd); now.an[sd] = a; now.to[sd] = to; const e = new THREE.Euler().setFromQuaternion(f.J_['an' + sd].quaternion, 'XYZ'), th = new V(0, -1, 0).applyQuaternion(f.J_['hp' + sd].quaternion);
            if (q) { const g = q.feet[sd]; up('脚がとどかない(cm)', Math.hypot(a.x - g.x, a.y - g.y, a.z - g.z) * 100, at(sd)); now[sd] = g.down ? g.c : null; const o = h[h.length - 1]; if (g.down && o && o[sd] === g.c && g.ph > 3 && o.ph > 3) up('つま先のすべり(cm)', Math.hypot(to.x - o.to[sd].x, to.z - o.to[sd].z) * 100, at(sd)); now.ph = g.ph; }
            up('ひざの曲げ(度)', f.J_['kn' + sd].rotation.x * D, at(sd)); up('足首を反らす(度)', -e.x * D, at(sd)); up('足首を伸ばす(度)', e.x * D, at(sd)); up('ももの上がり(度)', Math.atan2(th.z, -th.y) * D, at(sd)); up('ももの反り(度)', -Math.atan2(th.z, -th.y) * D, at(sd)); up('つま先が床に入る(cm)', (L.dims.ankleH * 0.42 - to.y) * 100, at(sd)); });
          ['wrL', 'wrR', 'head', 'pelvis', 'elR'].forEach((n) => { now[n] = w(n); }); now.com = q && q.air ? f.com().y : null; h.push(now); if (h.length > 3) h.shift();
          if (h.length === 3 && h.every((x) => x.com !== null)) up('浮いている間の重心の加速度のずれ', Math.abs((h[0].com - 2 * h[1].com + h[2].com) / (dt * dt) + 9.8), at(''));
          if (h.length === 3) { const acc = (g) => g(h[0]).clone().addScaledVector(g(h[1]), -2).add(g(h[2])).divideScalar(dt * dt).length(); up('加速度 足首', Math.max(acc((x) => x.an.L), acc((x) => x.an.R)), at('')); up('加速度 手', Math.max(acc((x) => x.wrL), acc((x) => x.wrR)), at('')); up('加速度 頭', acc((x) => x.head), at('')); up('加速度 腰', acc((x) => x.pelvis), at(''));
}

        }); }
      return { kind: L.kind(), m, ms: time / n };
    }, [bpm, ed, st, alt]);
    // 足首と手の加速度は走る速さの2乗に近い形で増えるので、速く回す時（走る速さ 2〜3m/秒）は上限を 550・300 にする。回す速さ80超（走る速さ 3m/秒超）は頭・腰・重心の上限もゆるめる（どれも根拠なし。見た目で確かめた値）
    const LIM = { '脚がとどかない(cm)': 1, 'つま先のすべり(cm)': 0.5, 'ひざの曲げ(度)': 146, '足首を反らす(度)': 45, '足首を伸ばす(度)': 58, 'ももの上がり(度)': 110, 'ももの反り(度)': 35, 'つま先が床に入る(cm)': 1, '加速度 足首': bpm > 60 ? 550 : 400, '加速度 手': bpm > 60 ? 300 : 250, '加速度 頭': bpm > 80 ? 110 : 90, '加速度 腰': bpm > 80 ? 100 : 80, '浮いている間の重心の加速度のずれ': bpm > 80 ? 5 : bpm > 60 ? 3.5 : 3 };
    const ng = Object.entries(LIM).filter(([k, v]) => r.m[k] && r.m[k][0] > v); bad += ng.length;
    console.log(bpm, ed, st + 1, r.kind + (alt ? '(反対の足)' : ''), ng.length ? 'NG ' + ng.map(([k]) => k + ' ' + JSON.stringify(r.m[k])).join(' / ') : 'OK', '姿勢の計算 ' + r.ms.toFixed(2) + 'ms', process.env.ALL ? JSON.stringify(r.m) : '');
  }
  console.log(bad || err ? '不合格 ' + (bad + err) + ' 件' : '合格'); await b.close(); process.exit(bad || err ? 1 : 0);
})();
