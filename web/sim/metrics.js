// Live figures of one building, from the engine events only. Times are never weighted.
// Every passenger who called counts, also while waiting or riding (time so far): two
// copies with the same passengers can then be compared at any moment.

const rootId = (request) => request.id.split('.')[0];      // a retry "R7.2" is the same person

export class LiveMetrics {
  constructor(engine) {
    this.engine = engine;
    this._open = new Map();                  // root id -> { callS, pickupS, wrong }
    this._calls = this._floorS = this._rideS = this._maxS = this._wrongWay = 0;
    this._positions = engine.cars.map((c) => c.position);
    engine.onEvent((e) => this._event(e));
  }

  _event({ timeS, kind, request }) {
    const id = rootId(request);
    if (kind === 'ASSIGN') {
      if (request.retryOf) return;           // the wait goes on from the first call
      this._calls++;
      this._open.set(id, { callS: request.timeS, pickupS: null, wrong: false });
    } else if (kind === 'PICKUP') {
      const p = this._open.get(id);
      p.pickupS = timeS;
      this._floorS += timeS - p.callS;
    } else {
      const p = this._open.get(id);
      this._rideS += timeS - p.pickupS;
      this._maxS = Math.max(this._maxS, timeS - p.callS);
      this._open.delete(id);
    }
  }

  /** Call after every engine step: finds riders whose car moves away from their target. */
  step() {
    this.engine.cars.forEach((car, i) => {
      const move = car.position - this._positions[i];
      this._positions[i] = car.position;
      if (!move) return;
      for (const { request } of car.passengers) {
        if ((request.dst - request.src) * move >= 0) continue;
        const p = this._open.get(rootId(request));
        if (!p.wrong) this._wrongWay++;
        p.wrong = true;
      }
    });
  }

  /** Sums up to now: { calls, floorS, rideS, maxS, wrongWay }. */
  report() {
    const now = this.engine.clockS;
    let { _floorS: floorS, _rideS: rideS, _maxS: maxS } = this;
    for (const { callS, pickupS } of this._open.values()) {
      if (pickupS === null) floorS += Math.max(0, now - callS);
      else rideS += Math.max(0, now - pickupS);
      maxS = Math.max(maxS, now - callS);
    }
    return { calls: this._calls, floorS, rideS, maxS, wrongWay: this._wrongWay };
  }
}

/** Figures to show for one or more reports: W, mean, floor wait, ride, max, wrong way. */
export function summary(reports) {
  const sum = (key) => reports.reduce((a, r) => a + r[key], 0);
  const calls = sum('calls'), floor = sum('floorS'), ride = sum('rideS'), per = Math.max(calls, 1);
  return { calls, total: floor + ride, mean: (floor + ride) / per, floor: floor / per, ride: ride / per,
           max: Math.max(0, ...reports.map((r) => r.maxS)), wrongWay: sum('wrongWay') };
}

/** Sign for a queue that keeps growing. Compares the mean number of people in the
 *  building over the last three parts of a window. */
export class OverloadDetector {
  constructor({ partS = 100, sampleS = 5, perCar = 10 } = {}) {
    Object.assign(this, { partS, sampleS, perCar, on: false });
    this._peak = 0;
    this._samples = [];
    this._next = 0;
  }

  /** @param people waiting and riding now */
  step(timeS, people, cars) {
    if (timeS < this._next) return;
    this._next = timeS + this.sampleS;
    this._samples.push(people);
    const n = Math.round(this.partS / this.sampleS);
    if (this._samples.length > 3 * n) this._samples.shift();
    if (this._samples.length < 3 * n) return;
    const mean = (k) => this._samples.slice(k * n, (k + 1) * n).reduce((a, x) => a + x, 0) / n;
    const [a, b, c] = [mean(0), mean(1), mean(2)], many = this.perCar * cars;
    if (this.on) {
      this._peak = Math.max(this._peak, c);
      this.on = c > many * 0.8 && c > this._peak * 0.8;              // off when the queue has shrunk
    } else if (c > many && b > a * 1.08 && c > b * 1.08) {
      this.on = true;
      this._peak = c;
    }
  }
}
