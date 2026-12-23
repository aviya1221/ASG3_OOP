// One building: transparent floors, glowing cars with doors, and the people.
// It reads a BuildingSim and never changes it.
import * as THREE from 'three';
import { boxes, disposeAll, glowTexture, instances, label, place } from './instances.js';
import { BACK_Z, CAR, cabinSlot, carColour, FLOOR_H, FRONT_Z, PERSON, PITCH, queueSlot, shaftX, SLAB_T, towerWidth }
  from './layout.js';

const MAX_PEOPLE = 800;                       // drawn per building; more are only counted
const WALK = 1.6;                             // how fast people take their place, 1 / simulated s
const LEAVE_S = 4;                            // simulated seconds until an arrived person is gone

const FIGURE = new THREE.LatheGeometry([      // a simple game piece: body, neck, head
  [0, 0], [0.2, 0], [0.22, 0.1], [0.19, 0.55], [0.23, 0.95], [0.13, 1.12], [0.08, 1.18],
  [0.15, 1.26], [0.17, 1.38], [0.12, 1.51], [0, 1.56],
].map(([x, y]) => new THREE.Vector2(x, y)), 10);

{                                             // light from above and from the street, baked in
  const { normal } = FIGURE.attributes, shade = [];
  for (let i = 0; i < normal.count; i++) {
    const v = 0.72 + 0.2 * normal.getY(i) + 0.14 * normal.getZ(i);
    shade.push(v, v, v);
  }
  FIGURE.setAttribute('color', new THREE.Float32BufferAttribute(shade, 3));
}

const rootId = (request) => request.id.split('.')[0];      // a retry "R7.2" is the same person

export class Tower {
  constructor(sim, x) {
    this.sim = sim;
    const { floors, elevators } = sim.building, n = elevators.length;
    this.low = floors[0];
    this.width = towerWidth(n);
    this.height = (floors[floors.length - 1] - this.low + 1) * FLOOR_H;
    this.group = new THREE.Group();
    this.group.position.x = x;
    this.shafts = elevators.map((_, i) => shaftX(i, n));
    this.colours = elevators.map((_, i) => new THREE.Color(carColour(i)));
    this.people = new Map();                  // root request id -> figure
    this._walls(floors);
    this._cars(n);
    this._labels(floors, elevators);

    this.figures = instances(FIGURE.clone(), new THREE.MeshBasicMaterial({ vertexColors: true }),
                             MAX_PEOPLE, { order: 1 });
    this.figures.setColorAt(0, this.colours[0]);           // creates the colour buffer
    this.figures.count = 0;
    this.group.add(this.figures);

    this._unsubscribe = sim.engine.onEvent((e) => {
      if (e.kind !== 'DROPOFF') return;
      const f = this.people.get(rootId(e.request));
      if (f) Object.assign(f, { left: 0, y: this.floorY(e.floor) });
    });
  }

  floorY(floor) {
    return (floor - this.low) * FLOOR_H + SLAB_T;
  }

  _walls(floors) {
    const w = this.width, d = FRONT_Z - BACK_Z, zc = (FRONT_Z + BACK_Z) / 2, box = new THREE.BoxGeometry(1, 1, 1);
    const levels = [...floors.map((f) => (f - this.low) * FLOOR_H), this.height];
    const slabs = instances(box, new THREE.MeshLambertMaterial(
      { color: 0xdfeaf5, transparent: true, opacity: 0.3, depthWrite: false }), levels.length, { order: 3 });
    // a thin line of light around every floor; it carries the shape of the building at night
    this.edge = new THREE.MeshBasicMaterial({ color: 0xffffff });
    const edges = instances(box.clone(), this.edge, levels.length * 3);
    levels.forEach((y, i) => {
      place(slabs, i, 0, y + SLAB_T / 2, zc, w, SLAB_T, d);
      place(edges, i * 3, 0, y + SLAB_T / 2, FRONT_Z, w + 0.1, SLAB_T, 0.1);
      for (const side of [0, 1]) {
        place(edges, i * 3 + 1 + side, (side - 0.5) * w, y + SLAB_T / 2, zc, 0.1, SLAB_T, d);
      }
    });
    this.glass = new THREE.MeshLambertMaterial(
      { color: 0x9cc8ea, transparent: true, opacity: 0.12, depthWrite: false, side: THREE.DoubleSide });
    const glass = new THREE.Mesh(new THREE.BoxGeometry(w, this.height, d), this.glass);
    glass.position.set(0, this.height / 2, zc);
    glass.renderOrder = 4;
    const posts = instances(box.clone(), new THREE.MeshLambertMaterial({ color: 0xb9c6d4 }), 4);
    [[-1, FRONT_Z], [1, FRONT_Z], [-1, BACK_Z], [1, BACK_Z]].forEach(([s, z], i) => {
      place(posts, i, s * w / 2, this.height / 2, z, 0.2, this.height, 0.2);
    });
    const roof = new THREE.Mesh(boxes([[w * 0.55, 0.9, 2.2, 0, 0.45, -0.2], [0.12, 3.4, 0.12, w * 0.2, 2.2, -0.2, 0.7]]),
                                new THREE.MeshLambertMaterial({ color: 0xaab7c4, vertexColors: true }));
    roof.position.y = this.height + SLAB_T;
    this.hit = new THREE.Mesh(new THREE.BoxGeometry(w, this.height + 5, d));    // for clicks only
    this.hit.position.set(0, this.height / 2 + 2, zc);
    this.hit.visible = false;
    this.hit.userData.tower = this;
    this.group.add(slabs, edges, glass, posts, roof, this.hit);
  }

  _cars(n) {
    const { w, h, d } = CAR, t = 0.1;
    const rails = instances(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshLambertMaterial({ color: 0x8496a9 }), n * 2);
    this.shafts.forEach((x, i) => {
      for (const side of [0, 1]) {
        place(rails, i * 2 + side, x + (side - 0.5) * (w + 0.24), this.height / 2, -d / 2 - 0.1, 0.07, this.height, 0.07);
      }
    });
    const glow = (options) => new THREE.MeshBasicMaterial(options);
    // coloured shell, open to the front
    this.shells = instances(boxes([[w, t, d, 0, t / 2, 0, 0.75], [w, t * 2, d, 0, h - t, 0, 1.15],
                                   [t, h, d, -w / 2 + t / 2, h / 2, 0, 0.85], [t, h, d, w / 2 - t / 2, h / 2, 0, 0.85]]),
                            glow({ vertexColors: true }), n);
    this.lamps = instances(new THREE.BoxGeometry(w - 2 * t, h - 3 * t, t).translate(0, h / 2, -d / 2 + t),
                           glow({ color: 0xfff1bf }), n);                      // lit back wall
    this.doors = instances(new THREE.BoxGeometry(1, h - 0.35, 0.06).translate(0, h / 2 - 0.05, 0),
                           glow({ transparent: true, opacity: 0.72, depthWrite: false }), n * 2, { order: 2 });
    this.halo = new THREE.PointsMaterial({ size: 8, map: glowTexture(), vertexColors: true, transparent: true,
                                           depthWrite: false, blending: THREE.AdditiveBlending });
    this.halos = new THREE.Points(new THREE.BufferGeometry()
      .setAttribute('position', new THREE.Float32BufferAttribute(new Float32Array(n * 3), 3))
      .setAttribute('color', new THREE.Float32BufferAttribute(this.colours.flatMap((c) => c.toArray()), 3)), this.halo);
    this.halos.frustumCulled = false;
    this.halos.renderOrder = 5;
    this.colours.forEach((c, i) => {
      this.shells.setColorAt(i, c);
      for (const side of [0, 1]) this.doors.setColorAt(i * 2 + side, c.clone().multiplyScalar(0.8));
    });
    this.group.add(rails, this.shells, this.lamps, this.doors, this.halos);
  }

  _labels(floors, elevators) {
    const font = (px) => `600 ${px}px system-ui, "Segoe UI", sans-serif`;
    const count = floors[floors.length - 1] - this.low + 1, row = Math.min(64, Math.floor(4096 / count));
    const numbers = label(row * 2, row * count, FLOOR_H * 2, this.height, (g) => {
      g.font = font(row * 0.42);
      g.textAlign = 'right';
      g.textBaseline = 'middle';
      g.lineWidth = row * 0.1;
      g.strokeStyle = 'rgba(10, 18, 38, .75)';
      g.fillStyle = '#ffffff';
      for (const f of floors) {
        const y = row * (count - (f - this.low) - 0.5);
        g.strokeText(f, row * 1.8, y);
        g.fillText(f, row * 1.8, y);
      }
    });
    numbers.position.set(-this.width / 2 - FLOOR_H - 0.1, this.height / 2, FRONT_Z);
    const ids = label(96 * elevators.length, 64, PITCH * elevators.length, PITCH * 2 / 3, (g) => {
      g.font = font(40);
      g.textAlign = 'center';
      g.textBaseline = 'middle';
      g.lineWidth = 9;
      g.strokeStyle = '#ffffff';
      elevators.forEach((e, i) => {
        g.fillStyle = carColour(i);
        g.strokeText(e.id, 96 * i + 48, 34);
        g.fillText(e.id, 96 * i + 48, 34);
      });
    });
    ids.position.set(0, this.height + 1.3, CAR.d / 2 + 0.2);
    this.group.add(numbers, ids);
    if (!this.sim.title) return;
    const title = label(128, 128, 7, 7, (g) => {           // the letter of a copy in compare mode
      g.fillStyle = 'rgba(14, 22, 42, .85)';
      g.beginPath();
      g.arc(64, 64, 60, 0, 2 * Math.PI);
      g.fill();
      g.font = font(84);
      g.textAlign = 'center';
      g.textBaseline = 'middle';
      g.fillStyle = '#ffffff';
      g.fillText(this.sim.title, 64, 70);
    });
    title.position.set(0, this.height + 6.6, CAR.d / 2 + 0.2);
    this.group.add(title);
  }

  /** Redraw for the current state. simS: simulated seconds since the last frame. */
  update(simS, night) {
    this.edge.color.setRGB(1, 1 - 0.18 * night, 1 - 0.5 * night);
    this.glass.opacity = 0.14 - 0.06 * night;
    this.halo.opacity = 0.12 + 0.6 * night;
    const { w, d } = CAR, half = w / 2 - 0.1, cars = this.sim.engine.cars;
    const ease = 1 - Math.exp(-WALK * simS);
    cars.forEach((car, i) => {
      const { position, opening } = this.sim.pose(i);
      const x = this.shafts[i], y = this.floorY(position);
      place(this.shells, i, x, y, 0);
      place(this.lamps, i, x, y, 0);
      this.halos.geometry.attributes.position.setXYZ(i, x, y + CAR.h / 2, d / 2);
      const panel = Math.max(0.04, half * (1 - opening));       // panels slide to the sides
      place(this.doors, i * 2, x - half + panel / 2, y, d / 2, panel, 1, 1);
      place(this.doors, i * 2 + 1, x + half - panel / 2, y, d / 2, panel, 1, 1);

      let k = 0;
      for (const stop of car.stops) {
        for (const p of stop.board) {                           // queue place among those on this floor
          const f = this._figure(p, i, x, this.floorY(stop.floor));
          f.floor = stop.floor;
          f.order = k++;
        }
      }
      car.passengers.forEach((p, seat) => {
        const slot = cabinSlot(seat), f = this._figure(p, i, x, y);
        f.order = -1;
        f.y = y + 0.1;
        f.tx = x + slot.x;
        f.tz = slot.z;
      });
      this._queue(i, x);
    });
    this._drawPeople(ease, simS);
    this.halos.geometry.attributes.position.needsUpdate = true;
    for (const mesh of [this.shells, this.lamps, this.doors]) mesh.instanceMatrix.needsUpdate = true;
  }

  _figure(p, car, x, y) {
    const id = rootId(p.request);
    let f = this.people.get(id);
    if (!f) {                                                   // walks in from the front edge
      f = { x: x + (Math.random() - 0.5) * 2, z: FRONT_Z - 0.3, tx: x, tz: FRONT_Z, y, size: 0,
            order: -1, floor: 0, left: null, car };
      this.people.set(id, f);
    }
    if (f.car !== car) f.car = car;                             // a retry may get another car
    return f;
  }

  /** Waiting people of one car: a queue per floor, first come first in line. */
  _queue(car, x) {
    const next = new Map();
    for (const f of this.people.values()) {
      if (f.car !== car || f.order < 0 || f.left !== null) continue;
      const k = next.get(f.floor) ?? 0, slot = queueSlot(k);
      next.set(f.floor, k + 1);
      f.y = this.floorY(f.floor);
      f.tx = x + slot.x;
      f.tz = slot.z;
    }
  }

  _drawPeople(ease, simS) {
    let n = 0;
    for (const [id, f] of this.people) {
      if (f.left !== null) {                                    // arrived: walks out and fades away
        f.left += simS;
        f.tx = this.shafts[f.car] + 1.2;
        f.tz = FRONT_Z - 0.4;
        if (f.left > LEAVE_S) {
          this.people.delete(id);
          continue;
        }
      }
      f.x += (f.tx - f.x) * ease;
      f.z += (f.tz - f.z) * ease;
      const full = f.left === null && f.order < 0 ? PERSON.riding : PERSON.waiting;
      const goal = f.left === null ? full : full * Math.min(1, (LEAVE_S - f.left) / 1.2);
      f.size += (goal - f.size) * Math.min(1, ease * 2);
      if (n >= MAX_PEOPLE) continue;
      place(this.figures, n, f.x, f.y, f.z, Math.max(0.01, f.size));
      this.figures.setColorAt(n++, this.colours[f.car]);
    }
    this.figures.count = n;
    this.figures.instanceMatrix.needsUpdate = true;
    this.figures.instanceColor.needsUpdate = true;
  }

  dispose() {
    this._unsubscribe();
    disposeAll(this.group);
    this.group.removeFromParent();
  }
}
