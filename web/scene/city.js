// The city scene: camera, buildings in a row, focus by click. Input: BuildingSim objects.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { fitDistance, FRONT_Z, streetPlaces, towerWidth } from './layout.js';
import { Street } from './street.js';
import { Tower } from './tower.js';

const FLIGHT_S = 1.1;
const CLICK_PX = 5;                           // a longer move is a camera drag

export class CityScene {
  /** @param onFocus called with the index of the building in focus, or -1 for the street */
  constructor(container, { onFocus = () => {} } = {}) {
    this.container = container;
    this.onFocus = onFocus;
    this.focused = -1;
    this.towers = [];
    this.insets = { left: 0, right: 0, top: 0, bottom: 0 };
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(38, 1, 1, 2000);
    this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    container.append(this.renderer.domElement);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    Object.assign(this.controls, { enableDamping: true, dampingFactor: 0.08, maxPolarAngle: 1.54, minDistance: 8 });
    this.controls.addEventListener('start', () => { this._flight = null; });
    this._watchClicks(this.renderer.domElement);
    new ResizeObserver(() => this._resize()).observe(container);
    this._resize();
  }

  /** Pixels at the edges that cards cover: the picture is centred in the rest. */
  setInsets({ left = 0, right = 0, top = 0, bottom = 0 }) {
    const now = this.insets;
    if (now.left === left && now.right === right && now.top === top && now.bottom === bottom) return;
    this.insets = { left, right, top, bottom };
    this._resize();
  }

  /** Show these buildings; a tower whose BuildingSim is unchanged is kept. */
  setBuildings(sims) {
    const widths = sims.map((s) => towerWidth(s.building.elevators.length));
    const { total, centres } = streetPlaces(widths), old = new Map(this.towers.map((t) => [t.sim, t]));
    this.towers = sims.map((sim, i) => {
      const tower = old.get(sim) ?? new Tower(sim, 0);
      old.delete(sim);
      tower.group.position.x = centres[i];
      this.scene.add(tower.group);
      return tower;
    });
    for (const tower of old.values()) tower.dispose();
    if (total !== this.total) {
      this.street?.dispose();
      this.street = new Street(this.scene, total);
      this.total = total;
    }
    this.focus(-1, { fly: false });
  }

  /** Move the camera to building i, or to the whole street (-1). */
  focus(i, { fly = true } = {}) {
    this.focused = i;
    const tower = this.towers[i], { fov, view } = this.camera, { left, right, top, bottom } = this.insets;
    const free = [view.fullWidth - left - right, view.fullHeight - top - bottom];
    const h = (tower ? tower.height : Math.max(...this.towers.map((t) => t.height)))
      + (this.towers.some((t) => t.sim.title) ? 5 : 0);
    const w = tower ? tower.width + 8 : this.total + 6;
    const target = new THREE.Vector3(tower ? tower.group.position.x : 0, h * 0.5, 1);
    const distance = fitDistance(w, h + 6, fov, free[0] / free[1]) * view.fullHeight / free[1] + FRONT_Z;
    const yaw = tower ? 0.42 : 0.3, pitch = tower ? 0.13 : 0.16;
    const position = new THREE.Vector3(Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), Math.cos(yaw) * Math.cos(pitch))
      .multiplyScalar(distance).add(target);
    this.controls.maxDistance = Math.max(260, distance * 1.6);
    if (fly && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
      this._flight = { t: 0, from: [this.camera.position.clone(), this.controls.target.clone()], to: [position, target] };
    } else {
      this._flight = null;
      this.camera.position.copy(position);
      this.controls.target.copy(target);
    }
    this.onFocus(i);
  }

  /** Draw one frame. wallS: real seconds, simS: simulated seconds since the last frame. */
  render({ wallS, simS, hour }) {
    if (this._flight) {
      const f = this._flight;
      f.t = Math.min(1, f.t + wallS / FLIGHT_S);
      const k = f.t * f.t * (3 - 2 * f.t);
      this.camera.position.lerpVectors(f.from[0], f.to[0], k);
      this.controls.target.lerpVectors(f.from[1], f.to[1], k);
      if (f.t === 1) this._flight = null;
    }
    this.controls.update();
    const night = this.street.update(hour, simS, this.camera);
    for (const tower of this.towers) tower.update(simS, night);
    this.renderer.render(this.scene, this.camera);
  }

  _watchClicks(canvas) {
    const ray = new THREE.Raycaster(), at = new THREE.Vector2();
    let down = null;
    const hit = (e) => {
      const r = canvas.getBoundingClientRect();
      at.set((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2);
      ray.setFromCamera(at, this.camera);
      const found = ray.intersectObjects(this.towers.map((t) => t.hit))[0];
      return found ? this.towers.indexOf(found.object.userData.tower) : -1;
    };
    canvas.addEventListener('pointerdown', (e) => { down = e.isPrimary && e.button === 0 ? [e.clientX, e.clientY] : null; });
    canvas.addEventListener('pointermove', (e) => { if (!e.buttons) canvas.style.cursor = hit(e) >= 0 ? 'pointer' : 'grab'; });
    canvas.addEventListener('pointerup', (e) => {
      if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > CLICK_PX) return;
      const i = hit(e);
      if (i >= 0) this.focus(i);
    });
  }

  _resize() {
    const w = Math.max(1, this.container.clientWidth), h = Math.max(1, this.container.clientHeight);
    this.renderer.setSize(w, h);
    const { left, right, top, bottom } = this.insets;
    this.camera.aspect = w / h;
    this.camera.setViewOffset(w, h, (right - left) / 2, (bottom - top) / 2, w, h);
    if (this.towers.length) this.focus(this.focused, { fly: false });
  }
}
