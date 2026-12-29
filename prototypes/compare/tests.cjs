// 画面の試験：動画を開く→瞬間が見つかる→操作。使い方: node prototypes/compare/tests.cjs <動画> <正解のずれ秒（動画の頭に足した静止の長さ）> [画面写真のパス]
// 動画は人形の開脚跳び（正解：ふみ切り0.68・手をつく0.90・着地1.38秒）を撮ったもの。児童の動画は使わない・置かない
// --truth 3.92,4.12,4.65：正解を別に渡す（人の動画をコマで見て決めた時刻。ずれ秒は 0）
// --local <フォルダ>：jsDelivr に届かない時、npm の中身（mpk/package）で代える
const { chromium } = require('playwright'), fs = require('fs'), path = require('path');
(async () => {
  const [vid, off, shot = ''] = process.argv.slice(2).filter((a, i, l) => !/^--/.test(a) && !/^--/.test(l[i - 1] || '')), li = process.argv.indexOf('--local'), loc = li > 0 ? process.argv[li + 1] : null;
  const b = await chromium.launch({ args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', ...(/y4m$/.test(vid) ? ['--use-file-for-fake-video-capture=' + path.resolve(vid)] : [])] }), p = await b.newPage({ viewport: { width: 1366, height: 640 } });
  const out = [], errs = []; p.on('request', r => { const u = r.url(); if (/^http/.test(u)) out.push(r.method() + ' ' + u); }); p.on('pageerror', e => errs.push(e.message)); p.on('console', m => { if (m.type() === 'error' && !/INFO|W0000|Feedback|OpenGL|gl_context/.test(m.text())) errs.push(m.text().slice(0, 300)); });
  if (loc) await p.route('https://cdn.jsdelivr.net/**', r => { const u = r.request().url(); r.fulfill({ headers: { 'access-control-allow-origin': '*' }, contentType: /js$/.test(u) ? 'text/javascript' : /wasm$/.test(u) ? 'application/wasm' : 'application/octet-stream', body: fs.readFileSync(/pose_lite/.test(u) ? __dirname + '/pose_lite.task' : loc + u.split('@0.10.14')[1]) }); });
  await p.goto('file://' + path.join(__dirname, 'index.html'));
  if (/y4m$/.test(vid)) { // カメラで2回とる（動画はくり返し流れるので、瞬間の間隔で確かめる）
    for (let i = 0; i < 2; i++) { if (i) await p.click('#again'); await p.click('#recBtn:enabled'); await p.waitForTimeout(5600); if (shot && !i) await p.screenshot({ path: shot.replace('.png', '-cam.png') }); const u = await p.evaluate(() => __cmp.cur && __cmp.cur.url); await p.click('#recBtn'); await p.waitForFunction(u => __cmp.cur && __cmp.cur.url !== u && __cmp.cur.w && !__cmp.busy, u, { timeout: 60000 });
      const m = await p.evaluate(() => __cmp.cur.m); console.log('カメラ', i + 1, await p.textContent('#perf'), '間隔', m && [m[1] - m[0], m[2] - m[1]].map(x => x.toFixed(2)).join('・') + '（正解 0.22・0.48）'); if (!m) break; }
    if (await p.locator('#oPrev:enabled').count()) { await p.click('#oPrev'); await p.waitForTimeout(500); if (shot) await p.screenshot({ path: shot }); await p.click('#play'); await p.waitForTimeout(1500); console.log('前の自分と再生', await p.evaluate(() => __cmp.tau.toFixed(2))); if (shot) await p.screenshot({ path: shot.replace('.png', '-play.png') }); }
    await p.click('#next'); await p.click('#dYes'); console.log('次の人へ：動画が残らない', await p.evaluate(() => __cmp.cur === null) ? '合格' : '不合格'); console.log('エラー', errs.length ? errs : 'なし'); await b.close(); return; }
  await p.setInputFiles('#file', vid); await p.waitForFunction(() => __cmp.cur && __cmp.cur.w && !__cmp.busy, null, { timeout: 60000 });
  const m = await p.evaluate(() => __cmp.cur.m), ti = process.argv.indexOf('--truth'), T = ti > 0 ? process.argv[ti + 1].split(',').map(Number) : [0.68, 0.9, 1.38];
  console.log(path.basename(vid), await p.textContent('#perf'));
  if (m) console.log('  正解との差（秒）', m.map((x, i) => (x - off - T[i]).toFixed(2)).join(' / '), Math.max(...m.map((x, i) => Math.abs(x - off - T[i]))) <= 0.1 ? '合格' : '不合格'); else console.log('  見つからず →', await p.textContent('#msg'));
  if (m) { await p.click('#bone'); await p.waitForTimeout(400); if (shot) await p.screenshot({ path: shot });
    await p.click('#moms button:nth-child(1)'); await p.click('#play'); await p.waitForTimeout(1500); const t = await p.evaluate(() => __cmp.tau); console.log('  再生で進む', t > 0.75 ? '合格' : '不合格 ' + t); await p.click('#play');
    await p.click('#moms button:nth-child(3)'); await p.click('#fix'); await p.click('#f1'); await p.click('#f1'); if (shot) await p.screenshot({ path: shot.replace('.png', '-fix.png') }); await p.click('#fixOk'); const m2 = await p.evaluate(() => __cmp.cur.m); console.log('  場面を直す', Math.abs(m2[2] - m[2] - 2 / 30) < 0.005 ? '合格' : '不合格'); }
  const bad = out.filter(u => !/^GET https:\/\/cdn\.jsdelivr\.net\//.test(u)); console.log('  通信', out.length + '件・部品を読む以外', bad.length + '件', bad.join(' ')); console.log('  エラー', errs.length ? errs : 'なし'); await b.close();
})().catch(e => { console.error(e); process.exit(1); });
