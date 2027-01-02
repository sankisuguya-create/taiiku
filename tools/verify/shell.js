// 学習BASE の中での開き方：枠（server/Taiiku.js の taiikuShell_）→ jsDelivr の本体 → 指定した技・場面で動くか。配信網が止まった時に次を試すか
// 使い方: node tools/verify/shell.js <three.min.jsのパス>   （jsDelivr の代わりに、手元の app/pages/ を返して確かめる）
const { chromium } = require('playwright'), fs = require('fs'), path = require('path'), vm = require('vm'), R = path.resolve(__dirname, '../..');
const out = (html) => ({ html, setTitle() { return this; }, addMetaTag() { return this; } });
const c = { HtmlService: { createHtmlOutput: out }, LB_APP_REPO: 'sankisuguya-create/taiiku', LB_APP_COMMIT: 'a'.repeat(40), LB_FILES: { 'taiiku/board': 'BOARD' } };
vm.createContext(c); vm.runInContext(fs.readFileSync(path.join(R, 'server/Taiiku.js'), 'utf8'), c);
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] }); let bad = 0; const say = (n, ok, x) => { console.log(ok ? 'ok ' : 'NG ', n, x || ''); if (!ok) bad++; };
  const open = async (q, down) => {
    const p = await b.newPage({ viewport: { width: 1366, height: 768 } }), got = [], err = []; p.on('pageerror', (e) => err.push(e.message));
    await p.route('**/*', (r) => { const u = r.request().url(); got.push(u); const m = u.match(/^https:\/\/(\w+)\.jsdelivr\.net\/gh\/sankisuguya-create\/taiiku@a{40}\/(app\/pages\/\w+\.html)$/);
      if (u === 'https://lb.test/') return r.fulfill({ contentType: 'text/html', body: c.doGet({ parameter: q }).html.replace('</body>', '<script async src="https://lb.test/submit.js"></script></body>') });
      if (u.endsWith('submit.js')) return r.fulfill({ contentType: 'text/javascript', body: 'if(!window.LB_SUBMIT){window.LB_SUBMIT=1;window.SUB=(window.SUB||0)+1;addEventListener("load",function(){var d=document.createElement("i");d.id="sub";document.body.appendChild(d)})}' });
      if (/three\.min\.js$/.test(u)) return r.fulfill({ path: process.argv[2], contentType: 'text/javascript' });
      if (m) return down.includes(m[1]) ? r.abort() : r.fulfill({ path: path.join(R, m[2]), contentType: 'text/plain; charset=utf-8', headers: { 'access-control-allow-origin': '*' } });
      return r.abort(); });
    await p.goto('https://lb.test/'); await p.waitForTimeout(down.length > 2 ? 1500 : 4000); return { p, got, err };
  };
  const V = [['koten', { page: 'roll', tech: 'koten', phase: '3', speed: 'vslow', loop: '1', ui: 'kid', view: '手本と同じ向き（横から）' }, []], ['sanju', { page: 'jumprope', tech: 'sanju', phase: '2', speed: 'vslow', loop: '1', ui: 'kid', view: '横から' }, []], ['', { page: 'vault' }, ['cdn']], ['', { page: 'longrope' }, []], ['', { page: 'cartwheel' }, []], ['', { page: 'chestpass' }, []]];
  await Promise.all(V.map(async ([tech, q, down]) => { const { p, err } = await open(q, down);
    const s = await p.evaluate((t) => ({ h1: (document.querySelector('h1') || {}).textContent, on: !t || document.getElementById('tech-' + t).getAttribute('aria-pressed') === 'true', play: (document.getElementById('play') || {}).textContent, canvas: !!document.querySelector('canvas'), sub: window.SUB, subUi: document.querySelectorAll('#sub').length }), tech);
    say(q.page + (tech && '/' + tech) + (down.length ? '（1つ目の配信網が止まった時）' : ''), s.canvas && s.on && !err.length && s.sub === 1 && s.subUi === 1 && (!q.loop || /止める/.test(s.play)), JSON.stringify(s) + err.join()); }));
  const z = await open({ page: 'vault' }, ['cdn', 'fastly', 'gcore']); say('全部止まった時は知らせる', /ひらけません/.test(await z.p.textContent('body')));
  c.LB_LOADER = { files: () => c.LB_FILES }; say('作戦ボードは取りこんだものを返す', c.doGet({ parameter: {} }).html === 'BOARD');
  console.log(bad ? '不合格 ' + bad : '合格'); await b.close(); process.exit(bad ? 1 : 0);
})();
