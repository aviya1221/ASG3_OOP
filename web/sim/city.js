// What the control panel does to the running city, without any page code.
// Structure changes restart one building; everything else acts on later calls only.
import { LiveTraffic, PRESETS } from '../engine/index.js';
import { defaultBuilding, LIMITS, presetOf, trafficAt } from './settings.js';
import { buildingConfig, BuildingSim, SharedTraffic, World } from './world.js';

const LETTERS = 'ABCD';

export class City {
  /** @param state from settings.js; @param onSims called when `sims` has new buildings */
  constructor(state, { onSims = () => {} } = {}) {
    this.buildings = state.buildings;
    this.hour = state.hour;
    this.compare = null;                     // { index, copies: [settings] }
    this._onSims = onSims;
    this._citySims = this.buildings.map((_, i) => this._make(i));
    this.world = new World(this._citySims, { speed: state.speed });
    if (state.compare) this.startCompare(state.compare.index, state.compare.copies);
  }

  /** The simulations on screen: one per building, or one per copy in compare mode. */
  get sims() {
    return this.world.sims;
  }

  _make(i) {
    const b = this.buildings[i];
    return new BuildingSim(buildingConfig(b), { seed: i + 1, settings: b.settings, ...trafficAt(b, this.hour) });
  }

  _show(sims, linked = false) {
    Object.assign(this.world, { sims, linked });
    this._onSims();
  }

  /** Buildings a scope means: one, or all for -1. In compare mode always the compared one. */
  _scope(i) {
    if (this.compare) return [this.compare.index];
    return i < 0 ? this.buildings.map((_, k) => k) : [i];
  }

  setBuildingCount(n) {
    if (this.compare) throw new Error('the number of buildings is fixed in compare mode');
    while (this.buildings.length > n) this.buildings.pop();
    while (this.buildings.length < n) this.buildings.push(defaultBuilding(this.buildings.length));
    this._citySims = this.buildings.map((_, i) => this._citySims[i] ?? this._make(i));
    this._show(this._citySims);
  }

  /** New floors or cars: restarts the buildings that really change (all copies in compare mode). */
  setStructure(i, change) {
    let changed = false;
    for (const k of this._scope(i)) {
      const b = this.buildings[k];
      if (Object.entries(change).every(([key, v]) => b[key] === v)) continue;
      Object.assign(b, change);
      this._citySims[k] = this._make(k);
      changed = true;
    }
    if (!changed) return;
    if (this.compare) this.startCompare(this.compare.index, this.compare.copies);
    else this._show([...this._citySims]);
  }

  /** @param change { traffic, rate } or one of them */
  setTraffic(i, change) {
    for (const k of this._scope(i)) Object.assign(this.buildings[k], change);
    this._applyTraffic();
  }

  setHour(hour) {
    this.hour = hour;
    this._applyTraffic();
  }

  _applyTraffic() {
    this.buildings.forEach((b, k) => {
      const now = trafficAt(b, this.hour);
      const sources = [this._citySims[k].traffic];
      if (this.compare?.index === k) sources.push(this._shared.source);
      for (const t of sources) {
        if (t.profile !== now.profile || t.arrivalsPerMinute !== now.arrivalsPerMinute) t.set(now);
      }
    });
  }

  /** New weights or detour switch. i: building or copy on screen, -1 for every building. */
  setSettings(i, change) {
    if (this.compare) {
      if (i < 0) return;                     // all copies alike would compare nothing
      this.compare.copies[i] = Object.freeze({ ...this.compare.copies[i], ...change });
      this.sims[i].setSettings(this.compare.copies[i]);
      return;
    }
    for (const k of this._scope(i)) {
      const b = this.buildings[k];
      b.settings = Object.freeze({ ...b.settings, ...change });
      this._citySims[k].setSettings(b.settings);
    }
  }

  settingsOf(i) {
    return this.compare ? this.compare.copies[i] : this.buildings[i].settings;
  }

  /** Copies of building `index` from time 0 with the same passengers. The city waits. */
  startCompare(index, copies = [PRESETS.balanced, PRESETS.classic]) {
    const b = this.buildings[index], config = buildingConfig(b);
    const source = new LiveTraffic(this._citySims[index].building, { seed: index + 1, ...trafficAt(b, this.hour) });
    this._shared = new SharedTraffic(source, copies.length);
    this.compare = { index, copies: [...copies] };
    this._show(copies.map((settings, k) => new BuildingSim(config,
      { settings, traffic: this._shared.reader(k), title: LETTERS[k] })), true);
  }

  /** Two to four copies; a new one gets a preset that is not on screen yet. */
  setCopies(n) {
    const [low, high] = LIMITS.copies, { index, copies } = this.compare, next = copies.slice(0, n);
    if (n < low || n > high || n === copies.length) return;
    for (const [name, preset] of Object.entries(PRESETS)) {
      if (next.length < n && !next.some((c) => presetOf(c) === name)) next.push(preset);
    }
    this.startCompare(index, next);
  }

  stopCompare() {
    this.compare = this._shared = null;
    this._show(this._citySims);
  }
}
