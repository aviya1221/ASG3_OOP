// The page: reads the link, makes the city, the panel and the scene, and runs the frame loop.
import { wrapHour } from './scene/layout.js';
import { City } from './sim/city.js';
import { FrameMeter } from './sim/meter.js';
import { makeLink, parseLink } from './sim/settings.js';
import { Panel } from './ui/panel.js';
import { TEXTS } from './ui/texts.js';

const DAY_RATE = 60;                          // the day runs 60 times faster than the elevators
const $ = (id) => document.getElementById(id);
const state = parseLink(location.search);
const language = state.lang ?? (navigator.language.startsWith('he') ? 'he' : 'en');

function problem(name) {
  $('problem').textContent = TEXTS[language][name];
  $('problem').hidden = false;
}

async function start() {
  const wide = matchMedia('(min-width: 801px)').matches;
  let { hour } = state, scene = null, panel = null, saving = 0;
  const city = new City(state, { onSims: showSims });

  /** New buildings on screen: keep the camera where it was if that building still exists. */
  let wasComparing = Boolean(city.compare);
  function showSims() {
    if (!scene) return;                       // still starting
    const comparing = Boolean(city.compare), same = comparing === wasComparing;
    const focused = same && panel.focused < city.sims.length ? panel.focused : -1;
    wasComparing = comparing;
    panel.focused = -1;
    panel.rebuild();
    scene.setBuildings(city.sims);
    if (focused >= 0) scene.focus(focused, { fly: false });
  }
  const link = () => {
    const { buildings, compare, world: { speed } } = city;
    history.replaceState(null, '', makeLink({ buildings, compare, speed, hour, lang: panel.lang }));
    return location.href;
  };
  panel = new Panel(city, { lang: language, actions: {
    focus: (i) => scene?.focus(i),
    setHour: (h) => { hour = h; },
    link,
    changed: () => {                          // the address follows the settings
      clearTimeout(saving);
      saving = setTimeout(link, 400);
    },
  } });
  panel.show(wide);
  $('figures').open = Boolean(city.compare);      // the small card leaves the street in view

  const { CityScene } = await import('./scene/city.js');
  try {
    scene = new CityScene($('view'), { onFocus: (i) => panel.focus(i) });
  } catch (error) {
    console.error(error);
    problem('noWebgl');
    return;
  }
  scene.setBuildings(city.sims);
  /** Tell the scene which part of the picture the status card covers. */
  const makeRoom = () => {
    const card = $('status').getBoundingClientRect(), view = $('view').getBoundingClientRect();
    if (innerWidth <= 800) {
      const row = $('buildings').offsetHeight;          // 0 while the panel hides it
      scene.setInsets({ top: Math.min(card.bottom, view.height * 0.55), bottom: row && row + 16 });
    } else if (panel.folded) {
      scene.setInsets({ top: card.bottom });
    } else {
      const side = document.documentElement.dir === 'rtl' ? 'right' : 'left';
      scene.setInsets({ [side]: Math.min(card.width + 16, view.width * 0.5) });
    }
  };
  const watch = new ResizeObserver(makeRoom);
  for (const id of ['status', 'view', 'buildings']) watch.observe($(id));
  $('hour').addEventListener('change', (e) => e.target.blur());
  addEventListener('keydown', (e) => { if (e.key === 'Escape') scene.focus(-1); });

  const meter = new FrameMeter();
  let last = performance.now(), shown = 0;
  scene.renderer.setAnimationLoop((now) => {
    const begin = performance.now(), wallS = Math.max(0, now - last) / 1000;
    last = now;
    const simS = city.world.advance(wallS);
    hour = wrapHour(hour + simS * DAY_RATE / 3600);
    city.setHour(hour);
    scene.render({ wallS, simS, hour });
    meter.add(wallS * 1000, performance.now() - begin);
    if (now - shown > 250) {
      shown = now;
      panel.tick(hour, meter.report().fps);
    }
  });
  window.elevatorCity = { city, scene, meter, panel };     // for the browser console and measurements
}

start().catch((error) => {
  console.error(error);
  problem('noStart');
});
