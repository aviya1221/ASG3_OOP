// Everything around the buildings: sky, sun, stars, road, trees, lamps, traffic, far city.
import * as THREE from 'three';
import { randomStream } from '../engine/traffic.js';
import { boxes, disposeAll, glowTexture, instances, place } from './instances.js';
import { BACK_Z, daylight, ROAD } from './layout.js';

const SKY = {
  uniforms: { top: { value: new THREE.Color() }, horizon: { value: new THREE.Color() } },
  vertexShader: `varying vec3 dir;
    void main() { dir = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
  fragmentShader: `uniform vec3 top; uniform vec3 horizon; varying vec3 dir;
    void main() {
      float h = clamp(normalize(dir).y * 1.6, 0.0, 1.0);
      gl_FragColor = vec4(mix(horizon, top, pow(h, 0.7)), 1.0);
      #include <colorspace_fragment>
    }`,
};
const FAR = 900;

export class Street {
  /** @param length of the row of buildings */
  constructor(scene, length) {
    this.scene = scene;
    this.group = new THREE.Group();
    this.random = randomStream(7);            // the same city at every visit
    this.half = Math.max(90, length / 2 + 60);
    this._sky();
    this._ground();
    this._plants();
    this._vehicles();
    this._farCity(length);
    scene.add(this.group);
    scene.fog = new THREE.Fog(0xffffff, 180, FAR);
  }

  _sky() {
    this.sky = new THREE.ShaderMaterial(
      { ...SKY, uniforms: THREE.UniformsUtils.clone(SKY.uniforms), side: THREE.BackSide, depthWrite: false });
    this.dome = new THREE.Group();            // follows the camera
    const sphere = new THREE.Mesh(new THREE.SphereGeometry(FAR, 32, 16), this.sky);
    sphere.renderOrder = -3;
    const points = [];
    for (let i = 0; i < 900; i++) {
      const a = this.random() * 2 * Math.PI, y = 0.05 + 0.95 * this.random(), r = Math.sqrt(1 - y * y);
      points.push(Math.cos(a) * r * FAR * 0.95, y * FAR * 0.95, Math.sin(a) * r * FAR * 0.95);
    }
    this.stars = new THREE.PointsMaterial({ color: 0xffffff, size: 1.8, sizeAttenuation: false,
                                            transparent: true, depthWrite: false, fog: false });
    const stars = new THREE.Points(new THREE.BufferGeometry()
      .setAttribute('position', new THREE.Float32BufferAttribute(points, 3)), this.stars);
    stars.renderOrder = -2;
    this.disc = new THREE.Mesh(new THREE.CircleGeometry(26, 40),
                               new THREE.MeshBasicMaterial({ fog: false, depthWrite: false, transparent: true }));
    this.disc.renderOrder = -1;
    this.dome.add(sphere, stars, this.disc);
    this.sun = new THREE.DirectionalLight(0xffffff, 2);
    this.ambient = new THREE.HemisphereLight(0xffffff, 0x6b7a68, 1.5);
    this.group.add(this.dome, this.sun, this.sun.target, this.ambient);
  }

  _ground() {
    const flat = (w, d, color, y, z) => {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(w, d).rotateX(-Math.PI / 2), new THREE.MeshLambertMaterial({ color }));
      m.position.set(0, y, z);
      this.group.add(m);
    };
    const width = ROAD.to - ROAD.from, mid = (ROAD.from + ROAD.to) / 2, long = FAR * 2;
    flat(long, long, 0x7d9a78, -0.12, 0);
    flat(long, ROAD.from - BACK_Z + 4, 0xc3c7cb, -0.06, (ROAD.from + BACK_Z - 4) / 2);
    flat(long, 5, 0xc3c7cb, -0.06, ROAD.to + 2.5);
    flat(long, width, 0x474d57, -0.03, mid);
    const n = Math.floor(this.half * 2 / 6);
    const dashes = instances(new THREE.BoxGeometry(2.6, 0.02, 0.18), new THREE.MeshBasicMaterial({ color: 0xe8e6da }), n);
    for (let i = 0; i < n; i++) place(dashes, i, -this.half + i * 6, 0, mid);
    this.group.add(dashes);
  }

  _plants() {
    const spots = [];
    for (let x = -this.half; x <= this.half; x += 9) spots.push([x, ROAD.from - 1.6], [x + 4, ROAD.to + 2]);
    const trunks = instances(new THREE.CylinderGeometry(0.14, 0.2, 1.8, 6).translate(0, 0.9, 0),
                             new THREE.MeshLambertMaterial({ color: 0x77583e }), spots.length);
    const crowns = instances(new THREE.IcosahedronGeometry(1.15, 1).translate(0, 2.5, 0),
                             new THREE.MeshLambertMaterial({ color: 0xffffff, flatShading: true }), spots.length);
    const green = new THREE.Color();
    spots.forEach(([x, z], i) => {
      const s = 0.8 + 0.5 * this.random();
      place(trunks, i, x, 0, z, s);
      place(crowns, i, x, 0, z, s);
      crowns.setColorAt(i, green.setHSL(0.27 + 0.08 * this.random(), 0.42, 0.36 + 0.1 * this.random()));
    });
    const posts = spots.filter((_, i) => i % 4 === 0).map(([x, z]) => [x + 4.5, z + 0.6]);
    const poles = instances(boxes([[0.12, 5, 0.12, 0, 2.5, 0], [0.12, 0.12, 1.6, 0, 5, 0.7]]),
                            new THREE.MeshLambertMaterial({ color: 0x3c4552 }), posts.length);
    this.bulb = new THREE.MeshBasicMaterial();
    this.pool = new THREE.MeshBasicMaterial({ color: 0xffd58a, map: glowTexture(), transparent: true, depthWrite: false,
                                              blending: THREE.AdditiveBlending });
    const bulbs = instances(new THREE.SphereGeometry(0.24, 10, 8), this.bulb, posts.length);
    const pools = instances(new THREE.PlaneGeometry(10, 10).rotateX(-Math.PI / 2), this.pool, posts.length, { order: 1 });
    posts.forEach(([x, z], i) => {
      place(poles, i, x, 0, z);
      place(bulbs, i, x, 4.85, z + 1.45);
      place(pools, i, x, 0.02, z + 1.45);
    });
    this.group.add(trunks, crowns, poles, bulbs, pools);
  }

  /** Road traffic; decoration only, it has no part in the simulation. */
  _vehicles() {
    const colours = [0xe9edf2, 0x2f3a4a, 0xb23a48, 0x3e6f9e, 0xd9a441, 0x8b95a1], n = 14;
    this.vehicles = Array.from({ length: n }, (_, i) => (
      { x: (this.random() * 2 - 1) * this.half, dir: i % 2 ? 1 : -1, speed: 7 + 3 * this.random() }));
    this.bodies = instances(boxes([[4, 0.8, 1.8, 0, 0.7, 0], [2.2, 0.65, 1.6, 0, 1.4, 0, 0.45],
                                   [3.4, 0.35, 1.9, 0, 0.2, 0, 0.12]]), new THREE.MeshLambertMaterial({ vertexColors: true }), n);
    this.beam = new THREE.MeshBasicMaterial();
    this.beams = instances(boxes([[0.1, 0.2, 0.35, 0, 0.75, -0.6], [0.1, 0.2, 0.35, 0, 0.75, 0.6]]), this.beam, n * 2);
    const c = new THREE.Color();
    for (let i = 0; i < n; i++) {
      this.bodies.setColorAt(i, c.setHex(colours[i % colours.length]));
      this.beams.setColorAt(i * 2, c.setHex(0xfff3c8));
      this.beams.setColorAt(i * 2 + 1, c.setHex(0xe03030));
    }
    this.group.add(this.bodies, this.beams);
  }

  /** Plain houses behind the street, with windows that light up in the evening. */
  _farCity(length) {
    const houses = [], windows = [], r = this.random, reach = length / 2 + 170;
    for (let row = 0; row < 3; row++) {
      for (let x = -reach; x < reach;) {
        const w = 12 + 12 * r(), h = 12 + (16 + 14 * row) * r(), d = 14, z = -34 - row * 34 - 8 * r();
        houses.push([x + w / 2, h, z, w, d]);
        for (let y = 2.5; y < h - 2; y += 3.4) {
          for (let wx = 1.8; wx < w - 1; wx += 2.6) if (r() < 0.42) windows.push([x + wx, y, z + d / 2 + 0.06]);
        }
        x += w + 3 + 7 * r();
      }
    }
    const blocks = instances(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshLambertMaterial(), houses.length);
    const c = new THREE.Color();
    houses.forEach(([x, h, z, w, d], i) => {
      place(blocks, i, x, h / 2, z, w, h, d);
      blocks.setColorAt(i, c.setHSL(0.58 + 0.06 * r(), 0.14, 0.62 + 0.14 * r()));
    });
    this.window = new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false });
    const lights = instances(new THREE.PlaneGeometry(1.2, 1.5), this.window, windows.length);
    windows.forEach(([x, y, z], i) => {
      place(lights, i, x, y, z);
      lights.setColorAt(i, c.setHSL(0.1 + 0.04 * r(), 0.9, 0.6 + 0.2 * r()));
    });
    this.group.add(blocks, lights);
  }

  /** @param simS simulated seconds since the last frame; returns how much night it is, 0..1 */
  update(hour, simS, camera) {
    const light = daylight(hour), { night } = light;
    this.sky.uniforms.top.value.setHex(light.top);
    this.sky.uniforms.horizon.value.setHex(light.horizon);
    this.scene.fog.color.setHex(light.horizon);
    this.stars.opacity = night * night;
    const moon = light.sunDirection[1] < 0, [x, y, z] = light.sunDirection.map((v, i) => (moon && i < 2 ? -v : v));
    this.sun.position.set(x * 100, Math.max(0.25, y) * 100, z * 100);
    this.sun.color.setHex(light.sun);
    this.sun.intensity = light.sunStrength;
    this.ambient.intensity = light.ambient;
    this.dome.position.copy(camera.position);
    this.disc.position.set(x * 700, y * 420 + 20, -620);          // always behind the buildings
    this.disc.lookAt(camera.position);
    this.disc.material.color.setHex(moon ? 0xe8ecff : light.sun);
    this.disc.scale.setScalar(moon ? 0.55 : 1);
    this.bulb.color.setRGB(0.55 + 0.45 * night, 0.55 + 0.33 * night, 0.55 + 0.1 * night);
    this.pool.opacity = 0.7 * night;
    this.window.opacity = night;
    this.beam.color.setScalar(0.55 + 0.45 * night);
    this.vehicles.forEach((v, i) => {
      v.x += v.dir * v.speed * Math.min(simS, 0.25);
      if (Math.abs(v.x) > this.half * 1.4) v.x = -v.dir * this.half * 1.4;
      const lane = v.dir > 0 ? ROAD.to - 2.4 : ROAD.from + 2.4;
      place(this.bodies, i, v.x, 0, lane);
      place(this.beams, i * 2, v.x + v.dir * 2, 0, lane);
      place(this.beams, i * 2 + 1, v.x - v.dir * 2, 0, lane);
    });
    this.bodies.instanceMatrix.needsUpdate = true;
    this.beams.instanceMatrix.needsUpdate = true;
    return night;
  }

  dispose() {
    disposeAll(this.group);
    this.group.removeFromParent();
  }
}
