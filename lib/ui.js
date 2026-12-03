// 共通の並べ替え（全ページ）。まれに使う操作の並び（見る向き・大きさ・見た目・本人の目線・表示）と注記を「くわしく」に畳む。
// 開いたかどうかは端末に覚える（覚えられなくても動く）。lang は外側の文書に無いことがあるので JS でも宣言する（原則3）。
(function () {
  try { document.documentElement.lang = 'ja'; } catch (e) { }
  var wrap = document.querySelector('.wrap'); if (!wrap) return;
  var ids = ['views', 'zooms', 'skins', 'fpv', 'shows'], rows = ids.map(function (id) { return document.getElementById(id); }).filter(Boolean);
  var note = wrap.querySelector('.note'); if (!rows.length) return;
  var d = document.createElement('details'); d.className = 'more'; d.id = 'more';
  var s = document.createElement('summary'); s.textContent = 'くわしく（見る向き・大きさ・見た目）'; d.appendChild(s);
  rows.forEach(function (r) { d.appendChild(r); }); if (note) d.appendChild(note);
  var hint = document.createElement('p'); hint.className = 'hint'; // 自分の動画と見比べる時のウィンドウの置き方（まれに使うので「くわしく」の中）
  hint.textContent = '自分の動画と見比べる：このウィンドウを画面の右か左の端へ動かすと、半分の大きさになります（Alt キーと ［ または ］ でも）。';
  d.appendChild(hint);
  wrap.appendChild(d);
  try { if (localStorage.getItem('taiiku.more') === '1') d.open = true; } catch (e) { }
  d.addEventListener('toggle', function () { try { localStorage.setItem('taiiku.more', d.open ? '1' : '0'); } catch (e) { } });
  var play = document.getElementById('play'); if (play) play.setAttribute('data-tier', 'main');
  var techs = document.getElementById('techs'), stage = document.querySelector('.stage'); // 順路：技を選ぶ → 見る → 再生 → 速さ・局面（全ページ同じ順）
  if (techs && stage && techs.compareDocumentPosition(stage) & Node.DOCUMENT_POSITION_PRECEDING) stage.parentNode.insertBefore(techs, stage);
  var fpOff = document.getElementById('fp-off'); if (fpOff && fpOff.getAttribute('aria-pressed') !== 'true') fpOff.click(); // 本人の目線の小窓は最初は閉じる（「くわしく」で選ぶ）
  // 局面の説明を畳む。速さが半分・実際の速さ・はやくなら自動で畳み、ゆっくりなら開く（読む時間がないため）。手で開け閉めしたら、次に速さを変えるまで保つ
  var ph = document.querySelector('.phase'), sp = document.getElementById('speeds');
  if (ph) {
    var tg = document.createElement('button'); tg.className = 'phase-toggle'; tg.type = 'button'; ph.appendChild(tg);
    var setFold = function (on) { ph.classList.toggle('folded', on); tg.textContent = on ? '説明 ▼' : '説明 ▲'; tg.setAttribute('aria-expanded', String(!on)); tg.setAttribute('aria-label', on ? '説明をひらく' : '説明をたたむ'); };
    setFold(false);
    tg.onclick = function () { setFold(!ph.classList.contains('folded')); };
    var fast = function () { var b = sp && sp.querySelector('[aria-pressed="true"]'); return !!b && /半分|実際|はやく/.test(b.textContent); };
    var last = null, sync = function () { var b = sp && sp.querySelector('[aria-pressed="true"]'), k = b ? b.textContent : ''; if (k !== last) { last = k; setFold(fast()); } }; // 速さが変わるたびに決め直す（手で開け閉めした状態は、次に速さを変えるまで）
    if (sp) { new MutationObserver(sync).observe(sp, { subtree: true, attributes: true, attributeFilter: ['aria-pressed'] }); sync(); }
  }
})();
