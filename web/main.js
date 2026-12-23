// The page: makes the city, runs the frame loop and fills the status card.
// The live control panel is card S23.
import { clockText, wrapHour } from './scene/layout.js';
import { FrameMeter } from './sim/meter.js';
import { buildingConfig, BuildingSim, World } from './sim/world.js';

const DAY_RATE = 60;                          // the light runs 60 times faster than the elevators
const $ = (id) => document.getElementById(id);
const TRAFFIC = { up_peak: 'morning traffic', down_peak: 'evening traffic', mixed: 'mixed traffic',
                  inter_floor: 'traffic between floors' };
const CITY = [
  { name: 'Offices', floors: 20, cars: 4, profile: 'up_peak', arrivalsPerMinute: 12 },
  { name: 'Homes', floors: 14, cars: 2, profile: 'down_peak', arrivalsPerMinute: 5 },
  { name: 'Hotel', floors: 26, cars: 5, profile: 'mixed', arrivalsPerMinute: 14 },
  { name: 'Hospital', floors: 11, cars: 3, profile: 'inter_floor', arrivalsPerMinute: 10 },
];

/** Address options: ?buildings=4&floors=20&cars=4&rate=10&speed=4&hour=8 */
function options() {
  const query = new URLSearchParams(location.search);
  const number = (name, low, high, fallback) => {
    const v = Number.parseFloat(query.get(name));
    return Number.isFinite(v) ? Math.min(high, Math.max(low, v)) : fallback;
  };
  const whole = (...args) => { const v = number(...args); return v && Math.round(v); };
  const floors = whole('floors', 5, 60), cars = whole('cars', 1, 8), rate = number('rate', 0, 60);
  const count = whole('buildings', 1, 6, CITY.length);
  return {
    speed: number('speed', 0.25, 32, 4), hour: number('hour', 0, 24, 8),
    city: Array.from({ length: count }, (_, i) => {
      const b = CITY[i % CITY.length];
      return { ...b, name: i < CITY.length ? b.name : `${b.name} 2`, floors: floors ?? b.floors,
               cars: cars ?? b.cars, arrivalsPerMinute: rate ?? b.arrivalsPerMinute };
    }),
  };
}

function problem(text) {
  $('problem').textContent = text;
  $('problem').hidden = false;
}

async function start() {
  const { speed, hour: startHour, city } = options();
  const sims = city.map((b, i) => new BuildingSim(buildingConfig(b),
    { seed: i + 1, profile: b.profile, arrivalsPerMinute: b.arrivalsPerMinute }));
  const world = new World(sims, { speed }), meter = new FrameMeter();
  let hour = startHour, focused = -1;

  const names = ['Whole street', ...city.map((b) => b.name)];
  const buttons = names.map((name, k) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = name;
    b.addEventListener('click', () => scene.focus(k - 1));
    $('buildings').append(b);
    return b;
  });
  const showFocus = (i) => {
    focused = i;
    buttons.forEach((b, k) => b.setAttribute('aria-pressed', String(k - 1 === i)));
    $('place').textContent = names[i + 1];
    const b = city[i];
    $('about').textContent = b ? `${b.floors} floors, ${b.cars} elevators, ${TRAFFIC[b.profile]}`
                               : 'Click a building to see it up close';
    showCounts();
  };
  const showCounts = () => {
    const sum = { waiting: 0, riding: 0, arrived: 0 };
    for (const sim of focused < 0 ? sims : [sims[focused]]) {
      for (const [key, n] of Object.entries(sim.counts())) sum[key] += n;
    }
    for (const [key, n] of Object.entries(sum)) $(key).textContent = n;
    $('clock').textContent = clockText(hour);
    if (document.activeElement !== $('hour')) $('hour').value = wrapHour(hour);
    $('fps').textContent = `${Math.round(meter.report().fps)} fps`;
  };

  const { CityScene } = await import('./scene/city.js');
  let scene;
  try {
    scene = new CityScene($('view'), { onFocus: showFocus });
  } catch (error) {
    console.error(error);
    problem('This browser cannot draw 3D (WebGL 2 is missing or turned off).');
    return;
  }
  scene.setBuildings(sims);
  $('hour').addEventListener('input', (e) => { hour = Number(e.target.value); });
  $('hour').addEventListener('change', (e) => e.target.blur());
  addEventListener('keydown', (e) => { if (e.key === 'Escape') scene.focus(-1); });

  let last = performance.now(), shown = 0;
  scene.renderer.setAnimationLoop((now) => {
    const begin = performance.now(), wallS = Math.max(0, now - last) / 1000;
    last = now;
    const simS = world.advance(wallS);
    hour = wrapHour(hour + simS * DAY_RATE / 3600);
    scene.render({ wallS, simS, hour });
    meter.add(wallS * 1000, performance.now() - begin);
    if (now - shown > 250) {
      shown = now;
      showCounts();
    }
  });
  window.elevatorCity = { world, scene, meter };           // for the browser console and measurements
}

start().catch((error) => {
  console.error(error);
  problem('The simulator could not start. Open it from a web server, not as a file (see web/README.md).');
});
