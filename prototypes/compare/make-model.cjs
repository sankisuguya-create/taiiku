// お手本の人形を、横からの絵（1秒30コマ）にして model-frames.js に書く。4GB の端末で 3D と骨格の読み取りを同時に動かさないため
// 使い方: node prototypes/compare/make-model.cjs <three.min.js のパス>（リポジトリの一番上で。ffmpeg が要る）
const { chromium } = require('playwright'), fs = require('fs'), os = require('os'), path = require('path'), cp = require('child_process');
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] }), p = await b.newPage({ viewport: { width: 1000, height: 900 } });
  await p.route('**/three.min.js', r => r.fulfill({ contentType: 'text/javascript', body: fs.readFileSync(process.argv[2], 'utf8') + ';{const a=THREE.Scene.prototype.add;THREE.Scene.prototype.add=function(){window.__sc=this;return a.apply(this,arguments)}}' }));
  await p.route('**/fonts.g*/**', r => r.abort());
  await p.setContent('<!doctype html><meta charset=utf-8><body>' + fs.readFileSync('app/pages/vault.html', 'utf8'));
  await p.waitForTimeout(1500); await p.click('#fp-off'); await p.click('#tech-kaikyaku'); await p.waitForTimeout(800);
  // 壁の文字は、左右を返した時に裏返るので消す
  await p.evaluate(() => { __sc.traverse(o => { if (o.material && o.material.map) o.visible = false; }); [...document.querySelectorAll('#views button')].find(b => b.textContent.includes('横から')).click(); });
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'mf-')), out = [], N = 66;
  for (let i = 0; i <= N; i++) {
    await p.evaluate(f => { const s = document.getElementById('seek'); s.value = f * s.max; s.dispatchEvent(new Event('input')); return new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); }, i / 30 / 2.6);
    await p.locator('#stage').screenshot({ path: d + '/a.png' });
    cp.execSync(`ffmpeg -y -loglevel error -i ${d}/a.png -vf "crop=iw*0.80:ih*0.72:iw*0.19:ih*0.14,scale=640:-2" -c:v libwebp -quality 60 ${d}/a.webp`);
    out.push(fs.readFileSync(d + '/a.webp').toString('base64'));
  }
  await b.close(); fs.rmSync(d, { recursive: true });
  fs.writeFileSync('prototypes/compare/model-frames.js', '// 生成物：make-model.cjs が app/pages/vault.html の開脚跳びから作る。直接直さない\nvar MODEL = ' + JSON.stringify({ fps: 30, m: [0.68, 0.90, 1.38], frames: out }) + ';\n');
  console.log(out.length + 'コマ', (fs.statSync('prototypes/compare/model-frames.js').size / 1e3).toFixed(0) + 'KB');
})();
