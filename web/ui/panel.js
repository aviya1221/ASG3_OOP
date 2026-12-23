// The control panel and the status card: reads the page, calls City, writes the page.
import { PRESETS } from '../engine/index.js';
import { clockText } from '../scene/layout.js';
import { summary } from '../sim/metrics.js';
import { LIMITS, presetOf, TRAFFIC } from '../sim/settings.js';
import { duration, RTL, TEXTS } from './texts.js';

const $ = (id) => document.getElementById(id);
const LETTERS = 'ABCD';
const ROWS = ['total', 'mean', 'floor', 'ride', 'max', 'wrongWay'];

/** The common value of a list, or null when they differ. */
const common = (list) => (list.every((v) => v === list[0]) ? list[0] : null);

function button(parent, onClick) {
  const b = document.createElement('button');
  b.type = 'button';
  b.addEventListener('click', onClick);
  parent.append(b);
  return b;
}

export class Panel {
  /** @param actions { focus(i), setHour(h), link() -> url, changed() } */
  constructor(city, { lang, actions }) {
    Object.assign(this, { city, lang, actions, focused: -1, copy: 0, fps: 0, folded: false, _each: [] });
    this._presets = Object.keys(PRESETS).map((name) => [name, button($('presets'), () => this._set(PRESETS[name]))]);
    this._traffic = Object.keys(TRAFFIC).map((name) => [name, button($('traffic'), () => {
      city.setTraffic(this.focused, { traffic: name });
      this._changed();
    })]);
    this._wire();
    this.setLanguage(lang);
  }

  get t() {
    return TEXTS[this.lang];
  }

  /** Buildings the city and traffic controls mean now. */
  _targets() {
    const { city, focused } = this;
    if (city.compare) return [city.buildings[city.compare.index]];
    return focused < 0 ? city.buildings : [city.buildings[focused]];
  }

  _settings() {
    const { city } = this;
    return city.compare ? [city.compare.copies[this.copy]] : this._targets().map((b) => b.settings);
  }

  _set(change) {
    this.city.setSettings(this.city.compare ? this.copy : this.focused, change);
    this._changed();
  }

  _changed() {
    this.refresh();
    this.actions.changed();
  }

  _wire() {
    const { city, actions } = this;
    const on = (id, event, act) => $(id).addEventListener(event, (e) => act(e.target));
    const live = (id, act) => on(id, 'input', (el) => {
      act(Number(el.value));
      this._changed();
    });
    live('speed', (v) => { city.world.speed = 2 ** v; });
    live('hour', (v) => actions.setHour(v));
    live('rate', (v) => city.setTraffic(this.focused, { rate: v }));
    live('floor-weight', (v) => this._set({ floorWeight: v }));
    live('cabin-weight', (v) => this._set({ cabinWeight: v }));
    on('detour', 'change', (el) => this._set({ allowDetour: el.checked }));
    // structure restarts a building: only when the slider is let go
    const structure = (id, act) => {
      on(id, 'input', (el) => { $(`${id}-out`).textContent = el.value; });
      on(id, 'change', (el) => {
        act(Number(el.value));
        this._changed();
      });
    };
    structure('count', (v) => city.setBuildingCount(v));
    structure('floors', (v) => city.setStructure(this.focused, { floors: v }));
    structure('cars', (v) => city.setStructure(this.focused, { cars: v }));
    structure('copies', (v) => city.setCopies(v));

    on('pause', 'click', () => {
      city.world.paused = !city.world.paused;
      this.refresh();
    });
    on('compare', 'click', () => {
      if (city.compare) city.stopCompare();
      else {
        this.copy = 0;
        city.startCompare(Math.max(0, this.focused));
        this.fold(false);
        $('figures').open = true;
      }
      this._changed();
    });
    on('again', 'click', () => {
      city.startCompare(city.compare.index, city.compare.copies);
      this._changed();
    });
    on('language', 'click', () => {
      this.setLanguage(this.lang === 'he' ? 'en' : 'he');
      actions.changed();
    });
    on('link', 'click', async () => {
      const url = actions.link();
      let done = true;
      try {
        await navigator.clipboard.writeText(url);
      } catch {
        done = false;                                      // not allowed here: the address bar has it
      }
      $('link-done').textContent = done ? this.t.linkDone : this.t.linkFail;
      setTimeout(() => { $('link-done').textContent = ''; }, 4000);
    });
    on('fold', 'click', () => this.fold(!this.folded));
    $('open-panel').addEventListener('click', () => {
      this.show(true);
      $('close-panel').focus();
    });
    $('close-panel').addEventListener('click', () => {
      this.show(false);
      $('open-panel').focus();
    });
  }

  show(open) {
    $('panel').hidden = !open;
    $('open-panel').setAttribute('aria-expanded', String(open));
    document.body.classList.toggle('panel-open', open);
  }

  /** The status card as one line with the name only, or with its figures. */
  fold(folded) {
    this.folded = folded;
    $('status-body').hidden = folded;
    $('status').classList.toggle('folded', folded);
    $('fold').textContent = folded ? '+' : '−';
    $('fold').setAttribute('aria-expanded', String(!folded));
    $('fold').title = folded ? this.t.unfold : this.t.fold;
    $('fold').setAttribute('aria-label', $('fold').title);
    this.tick(this.hour ?? 0, this.fps);
  }

  setLanguage(lang) {
    this.lang = lang;
    const { t } = this;
    Object.assign(document.documentElement, { lang, dir: RTL[lang] ? 'rtl' : 'ltr' });
    document.title = t.title;
    for (const el of document.querySelectorAll('[data-t]')) el.textContent = t[el.dataset.t];
    $('view').setAttribute('aria-label', t.view);
    $('buildings').setAttribute('aria-label', t.chooser);
    $('close-panel').setAttribute('aria-label', t.close);
    $('language').textContent = lang === 'he' ? 'English' : 'עברית';
    $('language').lang = lang === 'he' ? 'en' : 'he';
    $('link').textContent = `🔗 ${t.link}`;
    for (const [name, b] of this._presets) b.textContent = t.preset[name];
    for (const [name, b] of this._traffic) b.textContent = t.traffic[name];
    this._each = [];                                       // its labels are in the old language
    this.rebuild();
    this.fold(this.folded);
  }

  /** The buildings on screen are new, or the language is: make their buttons and the table. */
  rebuild() {
    const { city, t } = this, copies = city.compare?.copies;
    this.copy = Math.min(this.copy, (copies?.length ?? 1) - 1);
    $('buildings').replaceChildren();
    this._nav = [-1, ...city.sims.keys()].map((i) => {
      const b = button($('buildings'), () => this.actions.focus(i));
      b.dir = 'auto';
      return [i, b];
    });
    $('pick-copy').replaceChildren();
    this._copies = (copies ?? []).map((_, k) => {
      const b = button($('pick-copy'), () => {
        this.copy = k;
        this.refresh();
      });
      b.textContent = LETTERS[k];
      b.setAttribute('aria-label', t.settingsOf(LETTERS[k]));
      return b;
    });
    this._table(copies);
    this._eachBuilding();
    this.refresh();
  }

  _table(copies) {
    const { t } = this, table = $('table'), cell = (row, tag, text = '') => {
      const c = document.createElement(tag);
      c.textContent = text;
      row.append(c);
      return c;
    };
    table.replaceChildren();
    this._heads = [];
    if (copies) {
      const row = table.createTHead().insertRow();
      cell(row, 'th');
      this._heads = copies.map((_, k) => {
        const th = cell(row, 'th'), letter = document.createElement('b'), name = document.createElement('span');
        th.scope = 'col';
        letter.textContent = LETTERS[k];
        th.append(letter, name);
        return name;
      });
    }
    const body = table.createTBody();
    this._cells = ROWS.map((key) => {
      const row = body.insertRow();
      cell(row, 'th', t[key]).scope = 'row';
      return [key, Array.from({ length: copies?.length ?? 1 }, () => cell(row, 'td'))];
    });
  }

  /** One row per building with its own floors and elevators. Rows stay while the count does, to keep the focus. */
  _eachBuilding() {
    const { city, t } = this, n = city.buildings.length;
    if (this._each.length === n) return;
    const body = $('each').tBodies[0];
    body.replaceChildren();
    this._each = city.buildings.map((_, i) => {
      const row = body.insertRow(), name = document.createElement('th');
      name.scope = 'row';
      name.textContent = t.building[i];
      row.append(name);
      return Object.fromEntries(['floors', 'cars'].map((key) => {
        const input = document.createElement('input'), [min, max] = LIMITS[key];
        Object.assign(input, { type: 'number', min, max, step: 1, inputMode: 'numeric' });
        input.setAttribute('aria-label', `${t.building[i]}: ${t[key]}`);
        input.addEventListener('change', () => {
          const v = Math.round(input.valueAsNumber);
          if (Number.isFinite(v)) city.setStructure(i, { [key]: Math.min(max, Math.max(min, v)) });
          this._changed();                                 // also writes back a value out of range
        });
        row.insertCell().append(input);
        return [key, input];
      }));
    });
  }

  /** The camera went to building or copy i (-1: all). */
  focus(i) {
    this.focused = i;
    if (this.city.compare && i >= 0) this.copy = i;
    this.refresh();
  }

  /** Show the present settings in all controls. */
  refresh() {
    const { city, t, focused } = this, { compare, world } = city;
    const nameOf = (i) => t.building[i];
    const slider = (id, value, text) => {
      if (value !== null) $(id).value = value;
      $(`${id}-out`).textContent = value === null ? t.varies : text ?? value;
    };
    const press = (list, chosen) => {
      for (const [name, b] of list) b.setAttribute('aria-pressed', String(name === chosen));
    };
    const targets = this._targets(), of = (key) => common(targets.map((b) => b[key]));
    const scope = compare ? t.copies : focused < 0 ? t.scopeAll : t.scopeOne(nameOf(focused));
    for (const id of ['scope-traffic', 'scope-city']) $(id).textContent = scope;
    $('scope-method').textContent = compare ? t.settingsOf(LETTERS[this.copy]) : scope;

    slider('speed', Math.log2(world.speed), `\u200e×${world.speed}`);
    $('pause').textContent = world.paused ? `▶ ${t.resume}` : `⏸ ${t.pause}`;
    slider('count', city.buildings.length);
    $('count-row').hidden = Boolean(compare);
    slider('floors', of('floors'));
    slider('cars', of('cars'));
    $('each').hidden = Boolean(compare) || focused >= 0;
    this._each.forEach((inputs, i) => {
      for (const [key, input] of Object.entries(inputs)) input.value = city.buildings[i][key];
    });
    $('restart-help').textContent = compare ? t.restartCopies : t.restart;
    slider('rate', of('rate'));
    press(this._traffic, of('traffic'));
    $('traffic-help').textContent = t.trafficHelp[of('traffic')] ?? '';

    const all = this._settings(), setting = (key) => common(all.map((s) => s[key]));
    const preset = common(all.map((s) => presetOf(s) ?? 'custom'));
    press(this._presets, preset);
    $('preset-help').textContent = t.presetHelp[preset] ?? '';
    slider('floor-weight', setting('floorWeight'), setting('floorWeight')?.toFixed(2));
    slider('cabin-weight', setting('cabinWeight'), setting('cabinWeight')?.toFixed(2));
    const detour = setting('allowDetour');
    $('detour').checked = Boolean(detour);
    $('detour').indeterminate = detour === null;

    $('compare').textContent = compare ? t.compareStop : t.compareStart(nameOf(Math.max(0, focused)));
    $('again').hidden = $('compare-more').hidden = !compare;
    if (compare) slider('copies', compare.copies.length);
    this._copies.forEach((b, k) => b.setAttribute('aria-pressed', String(k === this.copy)));
    this._heads.forEach((h, k) => { h.textContent = t.preset[presetOf(compare.copies[k]) ?? 'custom']; });

    const label = (i) => (i < 0 ? (compare ? t.copies : t.street) : compare ? t.copy(LETTERS[i]) : nameOf(i));
    this._place = label(focused);
    this._names = this._nav.map(([i]) => label(i));
    press(this._nav, focused);
    const b = targets[0], about = () => t.about(b, t.traffic[b.traffic]);
    $('about').textContent = compare ? t.compareHint(nameOf(compare.index)) : focused < 0 ? t.streetHint : about();
    this.tick(this.hour ?? 0, this.fps);
  }

  /** Numbers that change while the simulation runs. */
  tick(hour, fps) {
    Object.assign(this, { hour, fps });
    const { city, t, focused } = this, { sims, compare } = city;
    const seen = focused < 0 ? sims : [sims[focused]], sum = { waiting: 0, riding: 0, arrived: 0 };
    for (const sim of seen) {
      for (const [key, n] of Object.entries(sim.counts())) sum[key] += n;
    }
    for (const [key, n] of Object.entries(sum)) $(key).textContent = n;
    const overloaded = seen.some((s) => s.overload.on);
    $('overload').hidden = !overloaded;
    $('place').textContent = `${this.folded && overloaded ? '⚠️ ' : ''}${this._place}`;
    this._nav.forEach(([i, b], k) => {
      const over = i >= 0 && sims[i].overload.on, text = `${over ? '⚠️ ' : ''}${this._names[k]}`;
      if (b.textContent !== text) b.textContent = text;
      b.title = over ? t.overloaded : '';
    });

    const columns = compare ? sims.map((s) => summary([s.metrics.report()]))
                            : [summary(seen.map((s) => s.metrics.report()))];
    $('average-box').hidden = Boolean(compare);            // the copies have their own columns
    $('average').textContent = duration(columns[0].mean, t);
    for (const [key, cells] of this._cells) {
      const values = columns.map((c) => c[key]);
      const texts = values.map((v) => (key === 'wrongWay' ? String(v) : duration(v, t)));
      const low = Math.min(...values), some = new Set(texts).size > 1;
      cells.forEach((cell, k) => {
        const best = some && texts[k] === texts[values.indexOf(low)];
        cell.textContent = texts[k];
        cell.classList.toggle('best', best);
        cell.title = best ? t.best : '';
      });
    }
    $('hour-out').textContent = clockText(hour);
    if (document.activeElement !== $('hour')) $('hour').value = hour;
    $('fps').textContent = `${Math.round(fps)} fps`;
  }
}
