// 場面と表示の段階（全ページ共通）。ページのボタンの作り（#techs の tech-…、#phases の ph0…、#speeds、#views、#play、#seek）を使う。
// 指定は window.__SCENE（学習BASE のサーバー server/Taiiku.js が渡す）か、URL の # の後ろ（プレビュー用。例 #ui=kid&tech=daijou&phase=2&speed=slow&view=横から&loop=1）。
//   tech  技（ボタン tech-<tech> を押し、技の切り替えは隠す）
//   phase 局面の番号（0から）。loop=1 なら、その局面の初めから次の局面の初めまでをくり返す
//   speed vslow（とてもゆっくり）・slow（ゆっくり）・normal（実際の速さ）
//   view  見る向きのボタンの名前（例 横から）
//   ui    kid（児童用：再生・速さ・局面だけ。ほかは「くわしく」に畳む）・kiosk（置き端末：操作を隠し、局面を大きくくり返す）
(function () {
  function parse() {
    var s = {}; try { if (window.__SCENE && typeof window.__SCENE === 'object') s = window.__SCENE; } catch (e) { }
    var h = String(location.hash || '').replace(/^#/, ''); if (h) h.split('&').forEach(function (kv) { var i = kv.indexOf('='); if (i > 0) { try { s[decodeURIComponent(kv.slice(0, i))] = decodeURIComponent(kv.slice(i + 1)); } catch (e) { } } });
    return s;
  }
  var S = parse(); if (!S || !Object.keys(S).length) return;
  var $ = function (id) { return document.getElementById(id); };
  var css = document.createElement('style'); document.head.appendChild(css);
  var rules = [];
  if (S.tech) rules.push('#techs{display:none}');
  if (S.ui === 'kid' || S.ui === 'kiosk') rules.push('#zooms,#skins,#fpv,#shows,#views,.note{display:none}');
  if (S.ui === 'kiosk') rules.push('.bar,#speeds,#phases,h1{display:none}', '.stage{max-height:78vh;aspect-ratio:auto;height:78vh}', '.phase{font-size:1.5rem;min-height:0}', '.phase h2{font-size:1.8rem}', '.phase p{font-size:1.35rem}');
  css.textContent = rules.join('\n');

  function when(test, fn, n) { n = n || 0; if (test()) return fn(); if (n > 150) return; setTimeout(function () { when(test, fn, n + 1); }, 100); }
  function ready() { var b = $('busy'); return $('ph0') && $('play') && $('seek') && !(b && b.style.display !== 'none' && b.style.display !== ''); }
  function speedBtn() {
    var bs = [].slice.call(($('speeds') || document).querySelectorAll('button')); if (!bs.length) return null;
    if (S.speed === 'normal') return bs.filter(function (b) { return /実際/.test(b.textContent); })[0] || bs[bs.length - 2];
    if (S.speed === 'vslow') return bs[0];
    if (S.speed === 'slow') return bs[1];
    return null;
  }
  function viewBtn() { return S.view ? [].slice.call(($('views') || document).querySelectorAll('button')).filter(function (b) { return b.textContent.trim() === String(S.view); })[0] : null; }
  function kidDetails() { // 児童用：畳んだ操作を「くわしく」から出せるように
    if (S.ui !== 'kid') return;
    var wrap = document.querySelector('.wrap'), rows = ['views', 'zooms', 'skins', 'fpv', 'shows'].map($).filter(Boolean); if (!wrap || !rows.length) return;
    var d = document.createElement('details'); d.style.cssText = 'background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:8px 12px';
    var sm = document.createElement('summary'); sm.textContent = 'くわしく（見る向き・大きさ・見た目）'; sm.style.cssText = 'min-height:48px;display:flex;align-items:center;font-weight:700;cursor:pointer'; d.appendChild(sm);
    rows.forEach(function (r) { d.appendChild(r); }); wrap.insertBefore(d, wrap.querySelector('.note'));
    css.textContent = css.textContent.replace('#zooms,#skins,#fpv,#shows,#views,.note{display:none}', '.note{display:none}');
  }
  function start() {
    kidDetails();
    if ((S.ui === 'kid' || S.ui === 'kiosk') && $('fp-off')) $('fp-off').click(); // 本人の目線の小窓は閉じる（見る所を1つに）
    var sb = speedBtn(); if (sb) sb.click();
    var vb = viewBtn(); if (vb) vb.click();
    var ph = parseInt(S.phase, 10), seek = $('seek'), play = $('play');
    if (isNaN(ph) || !$('ph' + ph)) { if (S.ui === 'kiosk' || S.loop) startPlay(); return; }
    $('ph' + ph).click(); var a = Number(seek.value), b = Number(seek.max);
    var nx = $('ph' + (ph + 1)); if (nx) { nx.click(); b = Number(seek.value); $('ph' + ph).click(); }
    if (!(b > a)) b = Number(seek.max);
    if (S.loop || S.ui === 'kiosk') { // その局面をくり返す（局面の初めに少し止まってから流す）
      setInterval(function () {
        var v = Number(seek.value);
        if (v >= b - 1 || v < a - 2) { seek.value = a; seek.dispatchEvent(new Event('input')); setTimeout(startPlay, 500); }
      }, 50);
      startPlay();
    }
  }
  function startPlay() { var p = $('play'); if (p && !/止める/.test(p.textContent)) p.click(); }
  function go() {
    if (S.tech && $('tech-' + S.tech)) { var tb = $('tech-' + S.tech); if (tb.getAttribute('aria-pressed') !== 'true') tb.click(); setTimeout(function () { when(ready, start); }, 200); }
    else when(ready, start);
  }
  if (document.readyState === 'complete') setTimeout(go, 50); else window.addEventListener('load', function () { setTimeout(go, 50); });
})();
