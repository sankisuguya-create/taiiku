// 拡大縮小の基準点を、カーソル（ホイール・トラックパッドのピンチ）や2本指の真ん中にする（全ページ共通。ページの中の cam・stage・zoom・setZoom を使う）。
// 指した点 Q が画面上で動かないように、注目点を Q の方へ寄せる：新しい注目点 = Q + (今の注目点 − Q) × (新しい大きさ ÷ 今の大きさ)。
// PAN は注目点のずれ。frame() で注目点に足し、LAST_T に今の注目点を残す。「もとの大きさ」で 0 に戻す。
const PAN = new THREE.Vector3(), LAST_T = new THREE.Vector3();
function zoomAt(nz, px, py) {
  const old = zoom; setZoom(nz); const f = zoom / old; if (!(f > 0) || Math.abs(f - 1) < 1e-6) return;
  const r = stage.getBoundingClientRect(); if (!r.width || !r.height) return;
  const ndc = new THREE.Vector2(((px - r.left) / r.width) * 2 - 1, -((py - r.top) / r.height) * 2 + 1);
  const rc = new THREE.Raycaster(); rc.setFromCamera(ndc, cam);
  const n = new THREE.Vector3(); cam.getWorldDirection(n);
  const Q = new THREE.Vector3(); if (!rc.ray.intersectPlane(new THREE.Plane().setFromNormalAndCoplanarPoint(n, LAST_T), Q)) return;
  const T2 = Q.clone().add(LAST_T.clone().sub(Q).multiplyScalar(f)), d = T2.clone().sub(LAST_T); PAN.add(d);
  // 次の描画を待たずにカメラも同じだけ動かしておく（ホイールを続けて回すと、描き直す前に次の計算が来るため）
  cam.position.copy(T2.clone().add(cam.position.clone().sub(LAST_T).multiplyScalar(f))); LAST_T.copy(T2); cam.lookAt(LAST_T); cam.updateMatrixWorld(true);
}
// 2本指：置いた時に指の真ん中の下にあった点 ANCHOR を、指を動かしても指の真ん中の下に付いてこさせる（拡大縮小と移動を同時に。地図アプリと同じ）
const ANCHOR = new THREE.Vector3(); let anchorOn = false;
function rayHit(px, py, through) {
  const r = stage.getBoundingClientRect(); if (!r.width || !r.height) return null;
  const rc = new THREE.Raycaster(); rc.setFromCamera(new THREE.Vector2(((px - r.left) / r.width) * 2 - 1, -((py - r.top) / r.height) * 2 + 1), cam);
  const n = new THREE.Vector3(); cam.getWorldDirection(n); const Q = new THREE.Vector3();
  return rc.ray.intersectPlane(new THREE.Plane().setFromNormalAndCoplanarPoint(n, through), Q) ? Q : null;
}
function pinchStart(px, py) { const q = rayHit(px, py, LAST_T); anchorOn = !!q; if (q) ANCHOR.copy(q); }
function pinchMove(nz, px, py) {
  const old = zoom; setZoom(nz); const f = zoom / old;
  if (f > 0 && Math.abs(f - 1) > 1e-6) { cam.position.copy(LAST_T.clone().add(cam.position.clone().sub(LAST_T).multiplyScalar(f))); cam.updateMatrixWorld(true); } // 注目点を中心に近づく・離れる
  if (!anchorOn) return;
  const h = rayHit(px, py, ANCHOR); if (!h) return;
  const d = ANCHOR.clone().sub(h); PAN.add(d); LAST_T.add(d); cam.position.add(d); cam.lookAt(LAST_T); cam.updateMatrixWorld(true); dirty = true; // 指の下へ ANCHOR を戻す
}
