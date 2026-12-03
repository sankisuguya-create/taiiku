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
