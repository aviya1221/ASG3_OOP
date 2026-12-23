// Small helpers around THREE.InstancedMesh: one draw call for many equal parts.
import * as THREE from 'three';

/** An instanced mesh whose parts are placed with `place` every frame (or once). */
export function instances(geometry, material, count, { order = 0 } = {}) {
  const mesh = new THREE.InstancedMesh(geometry, material, count);
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  mesh.frustumCulled = false;                 // the parts move, the bounds would be stale
  mesh.renderOrder = order;
  return mesh;
}

/** Move and scale part i (no rotation); writes the matrix directly, without objects. */
export function place(mesh, i, x, y, z, sx = 1, sy = sx, sz = sx) {
  const m = mesh.instanceMatrix.array, o = i * 16;
  m[o] = sx; m[o + 1] = 0; m[o + 2] = 0; m[o + 3] = 0;
  m[o + 4] = 0; m[o + 5] = sy; m[o + 6] = 0; m[o + 7] = 0;
  m[o + 8] = 0; m[o + 9] = 0; m[o + 10] = sz; m[o + 11] = 0;
  m[o + 12] = x; m[o + 13] = y; m[o + 14] = z; m[o + 15] = 1;
}

/** One geometry from several boxes [w, h, d, x, y, z, shade]; shade darkens the colour. */
export function boxes(list) {
  const position = [], normal = [], color = [], index = [];
  for (const [w, h, d, x, y, z, shade = 1] of list) {
    const box = new THREE.BoxGeometry(w, h, d).translate(x, y, z), base = position.length / 3;
    position.push(...box.attributes.position.array);
    normal.push(...box.attributes.normal.array);
    for (let i = 0; i < box.attributes.position.count; i++) color.push(shade, shade, shade);
    for (const i of box.index.array) index.push(base + i);
    box.dispose();
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(position, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(normal, 3));
  g.setAttribute('color', new THREE.Float32BufferAttribute(color, 3));
  g.setIndex(index);
  return g;
}

/** A flat label: `draw(ctx)` paints a canvas of pw x ph pixels shown at w x h units. */
export function label(pw, ph, w, h, draw) {
  const canvas = document.createElement('canvas');
  canvas.width = pw;
  canvas.height = ph;
  draw(canvas.getContext('2d'));
  const map = new THREE.CanvasTexture(canvas);
  map.colorSpace = THREE.SRGBColorSpace;
  map.anisotropy = 4;
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, h),
    new THREE.MeshBasicMaterial({ map, transparent: true, depthWrite: false, side: THREE.DoubleSide }));
  mesh.renderOrder = 6;
  return mesh;
}

/** A soft round spot, for the glow of cars and street lamps. */
export function glowTexture() {
  const canvas = document.createElement('canvas'), g = canvas.getContext('2d');
  canvas.width = canvas.height = 64;
  const spot = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  spot.addColorStop(0, 'rgba(255, 255, 255, 1)');
  spot.addColorStop(0.4, 'rgba(255, 255, 255, .45)');
  spot.addColorStop(1, 'rgba(255, 255, 255, 0)');
  g.fillStyle = spot;
  g.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(canvas);
}

/** Free the graphics memory of everything under `root`. */
export function disposeAll(root) {
  root.traverse((o) => {
    o.geometry?.dispose();
    if (o.material) {
      o.material.map?.dispose();
      o.material.dispose();
    }
    if (o.isInstancedMesh) o.dispose();
  });
}
