// Sizes, places and colours of the scene as plain numbers (no three.js), so that
// `node --test` can check them. Axes: x along the street, y up, z toward the road.
export const PALETTE = Object.freeze(                      // as in app/elevator_sim/view3d.py
  ['#0072B2', '#E69F00', '#009E73', '#CC79A7', '#D55E00', '#56B4E9', '#8C564B', '#7F7F7F']);
export const carColour = (i) => PALETTE[i % PALETTE.length];

export const FLOOR_H = 3.2;
export const SLAB_T = 0.18;
export const CAR = Object.freeze({ w: 2.2, h: 2.5, d: 2.0 });
export const PITCH = 3.1;                 // from one shaft to the next
export const BACK_Z = -1.5;
export const FRONT_Z = 5.6;               // the landing is between the doors and here
export const ROAD = Object.freeze({ from: 11, to: 20 });
const GAP = 11;                           // between two buildings

export const towerWidth = (cars) => cars * PITCH + 1.6;
export const shaftX = (i, cars) => (i - (cars - 1) / 2) * PITCH;

/** Centre x of every building, the whole street centred on 0. */
export function streetPlaces(widths) {
  const total = widths.reduce((a, w) => a + w, 0) + GAP * (widths.length - 1);
  let x = -total / 2;
  return { total, centres: widths.map((w) => {
    const centre = x + w / 2;
    x += w + GAP;
    return centre;
  }) };
}

/** Size of a person; larger than life, to be seen from the street view. */
export const PERSON = Object.freeze({ waiting: 1.75, riding: 1.2 });

/** Place of the k-th waiting passenger of a car, relative to the shaft centre. */
export function queueSlot(k) {
  const i = k % 15;                                        // a longer queue shares places
  return { x: ((i % 3) - 1) * 0.9, z: CAR.d / 2 + 0.8 + Math.floor(i / 3) * 0.8 };
}

/** Place of the k-th rider, relative to the car centre. */
export function cabinSlot(k) {
  const i = k % 16;
  return { x: ((i % 4) - 1.5) * 0.48, z: 0.66 - Math.floor(i / 4) * 0.44 };
}

/** Camera distance at which a w x h object fills most of the view. */
export function fitDistance(w, h, fovDeg, aspect) {
  const t = Math.tan(fovDeg * Math.PI / 360);
  return 1.15 * Math.max(h / (2 * t), w / (2 * t * aspect));
}

// hour, sky top, horizon, sunlight, sun strength, ambient strength, night (0 day .. 1 night)
const HOURS = [
  [0, 0x070b1f, 0x1a2444, 0x8fa8ff, 0.35, 0.55, 1],
  [5, 0x0d1433, 0x3a3558, 0x8fa8ff, 0.35, 0.6, 1],
  [6.5, 0x3f5f9c, 0xf6a77a, 0xffb27a, 1.3, 1.1, 0.45],
  [8, 0x4f93d8, 0xcfe3f2, 0xfff0d8, 2.2, 1.7, 0],
  [13, 0x3b86d6, 0xd6e9f7, 0xffffff, 2.6, 1.9, 0],
  [16.5, 0x4a88cc, 0xf0dfc0, 0xffe3b0, 2.2, 1.6, 0],
  [18.5, 0x3a3f7a, 0xf78a5c, 0xff9a5c, 1.2, 1.0, 0.55],
  [20, 0x0f1638, 0x4a3a62, 0x8fa8ff, 0.4, 0.65, 1],
  [24, 0x070b1f, 0x1a2444, 0x8fa8ff, 0.35, 0.55, 1],
];
const mix = (a, b, k) => a + (b - a) * k;
const mixColour = (a, b, k) => [16, 8, 0].reduce(
  (out, s) => out | Math.round(mix((a >> s) & 255, (b >> s) & 255, k)) << s, 0);

export const wrapHour = (h) => ((h % 24) + 24) % 24;

/** Light and sky at an hour of the day (any number; it wraps at 24). */
export function daylight(hour) {
  const h = wrapHour(hour);
  const i = HOURS.findIndex((row) => row[0] > h) - 1;
  const a = HOURS[i], b = HOURS[i + 1], k = (h - a[0]) / (b[0] - a[0]);
  const angle = (h - 6) / 12 * Math.PI;                    // rises at 6, sets at 18
  return {
    top: mixColour(a[1], b[1], k), horizon: mixColour(a[2], b[2], k), sun: mixColour(a[3], b[3], k),
    sunStrength: mix(a[4], b[4], k), ambient: mix(a[5], b[5], k), night: mix(a[6], b[6], k),
    sunDirection: [Math.cos(angle), Math.sin(angle), 0.45],
  };
}

export function clockText(hour) {
  const m = Math.floor(wrapHour(hour) * 60 + 1e-6) % 1440;
  return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
}
