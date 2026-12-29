// 骨格の点の列から、開脚跳びの3つの瞬間（ふみ切り・手をつく・着地）を探す。画面にもカメラにも触れない計算だけ（tests.cjs で確かめる）
// 点の番号は MediaPipe Pose：11・12 肩、15・16 手首、23・24 腰、27・28 足首。座標は動画の画素（下が＋）
var CompareCore = (function () {
  var mid = function (p, a, b) { return { x: (p[a].x + p[b].x) / 2, y: (p[a].y + p[b].y) / 2 }; };
  var med = function (a) { a = a.slice().sort(function (x, y) { return x - y; }); return a.length ? a[a.length >> 1] : 0; };
  function feat(s) {
    var p = s.lm, sh = mid(p, 11, 12), hp = mid(p, 23, 24), w = p[15].v >= p[16].v ? p[15] : p[16];
    return { t: s.t, sh: sh, hp: hp, wr: w, foot: Math.max(p[27].y, p[28].y), L: Math.hypot(sh.x - hp.x, sh.y - hp.y) };
  }
  // 粗い読み取り（1コマに複数人）から、いちばん横に進んだ人の列を選ぶ。順番待ちの子・補助の先生を外すため
  function pickMover(frames) { // frames:[{t,people:[lm]}] → [{t,lm}]
    var chains = [];
    frames.forEach(function (f) {
      var used = {};
      f.people.map(function (lm) { return { t: f.t, lm: lm, h: mid(lm, 23, 24), L: feat({ t: 0, lm: lm }).L }; }).forEach(function (q) {
        var best = -1, bd = 1e9;
        chains.forEach(function (c, i) {
          if (used[i]) return; var l = c[c.length - 1], dt = f.t - l.t; if (dt > 1.2) return;
          var v = c.length > 1 ? (l.h.x - c[c.length - 2].h.x) / Math.max(0.05, l.t - c[c.length - 2].t) : 0;
          var d = Math.hypot(q.h.x - (l.h.x + v * dt), q.h.y - l.h.y); if (d < bd && d < Math.max(q.L, l.L) * (1.2 + 5 * dt)) { bd = d; best = i; }
        });
        if (best >= 0) { chains[best].push(q); used[best] = 1; } else { chains.push([q]); used[chains.length - 1] = 1; }
      });
    });
    var top = null, tr = 0;
    chains.forEach(function (c) { if (c.length < 4) return; var xs = c.map(function (q) { return q.h.x; }), r = (Math.max.apply(0, xs) - Math.min.apply(0, xs)) / Math.max(1, med(c.map(function (q) { return q.L; }))); if (r > tr) { tr = r; top = c; } });
    return top && tr > 2 ? top : null;
  }
  // 跳び越す時刻の候補。全体を粗く見ると、速く跳んでいる間は人を見失いやすいので、見失った所をまず疑う
  function jumpTimes(chain, dur) {
    var L = med(chain.map(function (q) { return q.L; })), out = [], gap = 0.35, at = null, top = chain[0], end = chain[chain.length - 1];
    chain.forEach(function (q, i) {
      if (q.h.y < top.h.y) top = q;
      if (i && q.t - chain[i - 1].t > gap && Math.abs(q.h.x - chain[i - 1].h.x) > L) { gap = q.t - chain[i - 1].t; at = (q.t + chain[i - 1].t) / 2; }
    });
    var stop = chain.filter(function (q) { return Math.abs(q.h.x - end.h.x) < 0.5 * L; })[0];
    [at, end.t + 0.1, top.t, stop.t - 0.5].forEach(function (t) { if (t !== null && t > 0 && t < dur - 0.2 && !out.some(function (o) { return Math.abs(o - t) < 0.2; })) out.push(t); });
    return out;
  }
  function findMoments(samples) { // [{t,lm}] → {m:[ふみ切り,手をつく,着地], dir} か null
    var F = samples.map(feat); if (F.length < 8) return null;
    var L = med(F.map(function (f) { return f.L; })), c = 0;
    F.forEach(function (f, i) { if (f.hp.y < F[c].hp.y) c = i; });
    var gA = -1e9, gB = -1e9; F.forEach(function (f, i) { if (i <= c) gA = Math.max(gA, f.foot); if (i >= c) gB = Math.max(gB, f.foot); });
    var a = c, b = c;
    while (a > 0 && F[a].foot < gA - 0.25 * L) a--;
    while (b < F.length - 1 && F[b].foot < gB - 0.2 * L) b++;
    if (a === c || b === c || F[F.length - 1].t - F[b].t < 0.12 || gB < gA - 0.6 * L) return null; // 着地の後まで読めていない時は、決めない
    // 手をつく：体が最も倒れた時に近い姿勢（7割以上）の間で、手が肩の下へ初めて下りきった時。
    // 「手がいちばん低い時」で決めると、着地の前かがみと取り違える（人の動画で0.5秒ずれた。2026-12-29）
    var lean = function (f) { return Math.atan2(Math.abs(f.sh.x - f.hp.x), f.hp.y - f.sh.y); }, drop = function (f) { return f.wr.y - f.sh.y; }, top = 0, low = [], k = -1, i;
    for (i = a + 1; i < b; i++) top = Math.max(top, lean(F[i]));
    if (top < 0.6) return null; // 体が倒れていない（約35度未満）なら、跳び箱に手をついた形ではない
    for (i = a + 1; i < b; i++) if (lean(F[i]) >= 0.7 * top) low.push(drop(F[i]));
    low = med(low); // 1コマの読み違いに引っぱられないよう、いちばん低い所でなく真ん中の値
    if (low < 0.5 * L) return null;
    for (i = a + 1; i < b && k < 0; i++) if (lean(F[i]) >= 0.7 * top && drop(F[i]) >= 0.85 * low) k = i;
    var m = [F[a].t, Math.min(F[k].t + 0.05, (F[k].t + F[b].t) / 2), F[b].t], len = m[2] - m[0];
    if (!(m[0] < m[1] && m[1] < m[2]) || len < 0.3 || len > 1.8) return null;
    return { m: m, dir: F[F.length - 1].hp.x >= F[0].hp.x ? 1 : -1 };
  }
  function poseAt(S, t) { // 読んだコマの間は、前後の点から補う
    for (var i = 1; i < S.length; i++) if (S[i].t >= t) { var a = S[i - 1], b = S[i]; if (a.t > t + 0.02 || b.t - a.t > 0.11) return null; var f = Math.max(0, (t - a.t) / (b.t - a.t)); return a.lm.map(function (p, k) { return { x: p.x + (b.lm[k].x - p.x) * f, y: p.y + (b.lm[k].y - p.y) * f, v: Math.min(p.v, b.lm[k].v) }; }); }
    return null;
  }
  // 3つの瞬間を合わせて、手本の時刻 ⇔ その動画の時刻
  function warp(from, to, t) { var n = from.length - 1, i = 0; while (i < n - 1 && t > from[i + 1]) i++; return to[i] + (t - from[i]) * (to[i + 1] - to[i]) / (from[i + 1] - from[i]); }
  function anchors(m, dur) { return [Math.min(m[0] - 0.05, Math.max(0, m[0] - 0.5)), m[0], m[1], m[2], Math.max(m[2] + 0.05, Math.min(dur, m[2] + 0.7))]; }
  return { pickMover: pickMover, jumpTimes: jumpTimes, findMoments: findMoments, warp: warp, poseAt: poseAt, anchors: anchors, mid: mid, med: med };
})();
if (typeof module !== 'undefined') module.exports = CompareCore;
