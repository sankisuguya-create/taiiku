// 大縄跳び用の軽量デフォルメ人形（小学生の体育姿：つば付き帽子＋体操服、約3.8頭身）
// 顔はシンプルな太縦線の目2つだけ（鼻・口・耳なし）。
// 4GB児童端末でも無理なく動くよう、ジオメトリを共有しパーツ数（ドローコール）を最小限に抑えている。
// 前は +Z、人形の右は -X。腕・脚は下（-Y）へ伸びる。2関節IK（solve2 / armIK / legIK）対応。
function buildKidMannequin(THREE, opts) {
  opts = opts || {};
  const skinColor = opts.skin || '#f4cca6';
  const shirtColor = opts.shirt || '#f8fafc';
  const shortsColor = opts.shorts || '#2b4775';
  const capColor = opts.cap || '#f8fafc';
  const shoeRColor = opts.shoe || '#ffffff';
  const shoeLColor = opts.shoeL || '#8e9aa6'; // 左足の上靴は区別のために灰色
  const badgeColor = opts.badge || null;
  const badgeText = opts.badgeText || null;

  // ジオメトリキャッシュ（全人形で共有）
  const C = (buildKidMannequin._geo = buildKidMannequin._geo || {
    head: new THREE.SphereGeometry(0.155, 16, 12),
    capDome: new THREE.SphereGeometry(0.163, 14, 8, 0, Math.PI * 2, 0, Math.PI * 0.425),
    capVisor: new THREE.CylinderGeometry(0.138, 0.150, 0.018, 10, 1, false, -Math.PI * 0.35, Math.PI * 0.70),
    torso: new THREE.CylinderGeometry(0.135, 0.125, 0.36, 10),
    pelvis: new THREE.CylinderGeometry(0.128, 0.122, 0.15, 10),
    upperArm: new THREE.CylinderGeometry(0.044, 0.035, 0.19, 7),
    foreArm: new THREE.CylinderGeometry(0.034, 0.038, 0.21, 7), // 手先まで一体でドローコール削減
    thigh: new THREE.CylinderGeometry(0.058, 0.044, 0.24, 7),
    shank: new THREE.CylinderGeometry(0.042, 0.034, 0.23, 7),
    shoe: new THREE.BoxGeometry(0.074, 0.056, 0.145),
  });

  // 頭に描く平面ペイントの目（上下の端が丸い太縦線2本のみ、鼻・口・耳なし）テクスチャを肌色ごとに共有
  const headTexCache = (buildKidMannequin._headTex = buildKidMannequin._headTex || {});
  if (!headTexCache[skinColor]) {
    const cv = document.createElement('canvas');
    cv.width = 512; cv.height = 256;
    const ctx = cv.getContext('2d');
    ctx.fillStyle = skinColor;
    ctx.fillRect(0, 0, 512, 256);
    // SphereGeometry の +Z 正面は u = 0.25 (x = 128)。赤道やや下 (y = 136) に上下が丸い太縦線の目を2本ペイント
    ctx.fillStyle = '#222a33';
    const drawEye = (cx, cy, w, h) => {
      const r = w / 2;
      ctx.beginPath();
      ctx.arc(cx, cy - h / 2 + r, r, Math.PI, 0);
      ctx.arc(cx, cy + h / 2 - r, r, 0, Math.PI);
      ctx.closePath();
      ctx.fill();
    };
    drawEye(128 - 22, 136, 12, 36);
    drawEye(128 + 22, 136, 12, 36);
    const tex = new THREE.CanvasTexture(cv);
    headTexCache[skinColor] = tex;
  }

  const lam = (c) => new THREE.MeshLambertMaterial({ color: c });
  const mats = {
    skin: lam(skinColor),
    head: new THREE.MeshLambertMaterial({ map: headTexCache[skinColor] }),
    shirt: lam(shirtColor),
    shorts: lam(shortsColor),
    cap: lam(capColor),
    shoeR: lam(shoeRColor),
    shoeL: lam(shoeLColor),
  };

  const root = new THREE.Group();
  const body = new THREE.Group();
  root.add(body);

  const J_ = {};
  const allMeshes = [];
  const J = (p, name, x, y, z) => {
    const g = new THREE.Group();
    g.position.set(x || 0, y || 0, z || 0);
    p.add(g);
    if (name) J_[name] = g;
    return g;
  };
  const addM = (geo, mat, p, x, y, z, rx, ry, rz) => {
    const m = new THREE.Mesh(geo, mat);
    m.position.set(x || 0, y || 0, z || 0);
    if (rx || ry || rz) m.rotation.set(rx || 0, ry || 0, rz || 0);
    p.add(m);
    allMeshes.push(m);
    return m;
  };

  // 寸法（身長 約1.34m）
  const T1 = 0.24;
  const T2 = 0.23;
  const ankleH = 0.056;
  const hipY = T1 + T2 + ankleH;
  const ARM1 = 0.19;
  const ARM2 = 0.18;

  // 胴体と背骨
  J(body, 'pelvis', 0, hipY, 0);
  addM(C.pelvis, mats.shorts, J_.pelvis, 0, 0.04, 0);

  J(J_.pelvis, 'spine', 0, 0.10, 0);
  J(J_.spine, 'chest', 0, 0.17, 0);
  const torsoMesh = addM(C.torso, mats.shirt, J_.spine, 0, 0.18, 0);
  torsoMesh.scale.set(1.06, 1, 0.84);

  // 胸・背中のゼッケン／マーク（必要な子だけ）
  if (badgeColor || badgeText) {
    const cv = document.createElement('canvas');
    cv.width = 128;
    cv.height = 128;
    const ctx = cv.getContext('2d');
    if (badgeColor) {
      ctx.fillStyle = badgeColor;
      ctx.beginPath();
      ctx.arc(64, 64, 48, 0, Math.PI * 2);
      ctx.fill();
    }
    if (badgeText) {
      ctx.fillStyle = badgeColor ? '#ffffff' : '#d63a2f';
      ctx.font = 'bold 68px "Zen Maru Gothic","Hiragino Maru Gothic ProN",sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(badgeText, 64, 68);
    }
    const bMat = new THREE.MeshLambertMaterial({ map: new THREE.CanvasTexture(cv), transparent: true, depthWrite: false });
    const bGeo = new THREE.PlaneGeometry(0.15, 0.15);
    addM(bGeo, bMat, J_.spine, 0, 0.19, 0.118);
    addM(bGeo, bMat, J_.spine, 0, 0.19, -0.118, 0, Math.PI, 0);
  }

  // 首と頭（頭に平面ペイントされた太縦線の目2つだけ。鼻・口・耳なし）
  J(J_.chest, 'neck', 0, 0.18, 0);
  J(J_.neck, 'head', 0, 0.05, 0);

  const headPosY = 0.145;
  addM(C.head, mats.head, J_.head, 0, headPosY, 0);
  const capDome = addM(C.capDome, mats.cap, J_.head, 0, headPosY + 0.004, 0);
  capDome.scale.set(1.02, 1.0, 1.02);
  addM(C.capVisor, mats.cap, J_.head, 0, headPosY + 0.042, 0.082, 0.12, 0, 0);

  // 腕・脚（パーツを統合して1体あたりのドローコールを最小化）
  const handC = {};
  [['R', -1], ['L', 1]].forEach(([sd, sx]) => {
    const sh = J(J_.chest, 'sh' + sd, sx * 0.172, 0.12, 0);
    addM(C.upperArm, mats.shirt, sh, 0, -ARM1 / 2, 0);
    const el = J(sh, 'el' + sd, 0, -ARM1, 0);
    addM(C.foreArm, mats.skin, el, 0, -ARM2 / 2 - 0.01, 0);
    const wr = J(el, 'wr' + sd, 0, -ARM2, 0);
    const hc = new THREE.Object3D();
    hc.position.set(0, -0.03, 0);
    wr.add(hc);
    handC[sd] = hc;

    const hp = J(J_.pelvis, 'hp' + sd, sx * 0.068, -0.01, 0);
    addM(C.thigh, mats.shorts, hp, 0, -T1 / 2, 0);
    const kn = J(hp, 'kn' + sd, 0, -T1, 0);
    addM(C.shank, mats.skin, kn, 0, -T2 / 2, 0);
    const an = J(kn, 'an' + sd, 0, -T2, 0);
    addM(C.shoe, sd === 'L' ? mats.shoeL : mats.shoeR, an, 0, -ankleH * 0.5, 0.028);
  });

  // 2関節IK（ひざ sign>0 は通常時約38°以上曲げた自然な上限。踏み切り蹴り出し時 stretch=0..1 だけ少し伸ばす表現を許容）
  const v3 = (x, y, z) => new THREE.Vector3(x, y, z);
  function solve2(j1, j2, T, P, A, B, sign, stretch) {
    const S = j1.position.clone();
    const d = T.clone().sub(S);
    const Rr = A + B;
    const raw = d.length();
    const st = Math.max(0, Math.min(1, stretch || 0));
    const k0 = sign > 0 ? (0.90 + 0.065 * st) * Rr : 0.99 * Rr;
    const sp = sign > 0 ? (0.045 - 0.022 * st) * Rr : 0.0095 * Rr;
    const len = raw < k0 ? raw : k0 + sp * (1 - Math.exp(-(raw - k0) / sp));
    d.setLength(Math.max(len, Math.abs(A - B) * 1.01));
    const l = d.length();
    const dirT = d.clone().normalize();
    const a = Math.acos(Math.min(1, Math.max(-1, (A * A + l * l - B * B) / (2 * A * l))));
    const pole = P.clone().sub(dirT.clone().multiplyScalar(P.dot(dirT))).normalize();
    const dirU = dirT.clone().multiplyScalar(Math.cos(a)).add(pole.clone().multiplyScalar(Math.sin(a))).normalize();
    const E = S.clone().add(dirU.clone().multiplyScalar(A));
    const dirF = S.clone().add(d).sub(E).normalize();
    const Y = dirU.clone().negate();
    let Z = dirF.clone().sub(dirU.clone().multiplyScalar(dirF.dot(dirU)));
    if (Z.lengthSq() < 1e-8) Z = pole.clone().multiplyScalar(-sign);
    Z.normalize();
    if (sign > 0) Z.negate();
    const X = new THREE.Vector3().crossVectors(Y, Z).normalize();
    j1.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(X, Y, Z));
    const bend = Math.acos(Math.min(1, Math.max(-1, dirU.dot(dirF))));
    j2.rotation.set(sign * bend, 0, 0);
  }

  function armIK(sd, target, pole) {
    root.updateMatrixWorld(true);
    solve2(J_['sh' + sd], J_['el' + sd], J_.chest.worldToLocal(target.clone()), pole, ARM1, ARM2, -1);
    root.updateMatrixWorld(true);
  }

  function legIK(sd, targetW, sx, stretch) {
    root.updateMatrixWorld(true);
    solve2(J_['hp' + sd], J_['kn' + sd], J_.pelvis.worldToLocal(targetW.clone()), v3(sx * 0.06, 0.1, 1).normalize(), T1, T2, 1, stretch);
    J_['an' + sd].rotation.set(0, 0, 0);
  }

  const eye = new THREE.Object3D();
  eye.position.set(0, headPosY, 0.12);
  J_.head.add(eye);

  function aimHead(target, k) {
    if (!target || k <= 0) return;
    root.updateMatrixWorld(true);
    const p = v3(0, 0, 0);
    eye.getWorldPosition(p);
    const q = new THREE.Quaternion();
    J_.head.getWorldQuaternion(q);
    const fwd = v3(0, -0.15, 1).normalize().applyQuaternion(q);
    const want = target.clone().sub(p).normalize();
    const full = new THREE.Quaternion().setFromUnitVectors(fwd, want);
    const part = new THREE.Quaternion().slerp(full, k);
    const pq = new THREE.Quaternion();
    J_.head.parent.getWorldQuaternion(pq);
    const wq = new THREE.Quaternion();
    J_.head.getWorldQuaternion(wq);
    J_.head.quaternion.copy(pq.invert().multiply(part.multiply(wq)));
    const e = new THREE.Euler().setFromQuaternion(J_.head.quaternion, 'YXZ');
    const D = Math.PI / 180;
    J_.head.rotation.set(
      Math.max(-25 * D, Math.min(25 * D, e.x)),
      Math.max(-45 * D, Math.min(45 * D, e.y)),
      Math.max(-15 * D, Math.min(15 * D, e.z)),
      'YXZ'
    );
  }

  function setFade(faded) {
    allMeshes.forEach((m) => {
      if (!m.material) return;
      const isBadge = m.material.transparent && !faded && m.geometry && m.geometry.type === 'PlaneGeometry';
      m.material.transparent = faded || isBadge;
      m.material.opacity = faded ? 0.2 : 1;
      m.material.depthWrite = !faded && !isBadge;
    });
  }

  return {
    root,
    body,
    J_,
    handC,
    eye,
    solve2,
    armIK,
    legIK,
    aimHead,
    setFade,
    dims: { hipY, T1, T2, ankleH, ARM1, ARM2, headTopY: 1.32 },
  };
}
