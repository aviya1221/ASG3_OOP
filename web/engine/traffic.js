// Live request generator: the traffic model of docs/08 (Poisson arrivals, call-type
// shares per profile), but calls are made while the run goes on, so rate and profile
// can change at any moment. It has its own random stream: the lists differ from
// Python's RequestGenerator for the same seed, the statistics do not.

export const PROFILES = Object.freeze(['up_peak', 'down_peak', 'inter_floor', 'mixed']);

/** [incoming, outgoing, inter-floor] probabilities of a profile. */
export function shares(profile, s) {
  switch (profile) {
    case 'up_peak': return [s, 2 / 3 * (1 - s), 1 / 3 * (1 - s)];
    case 'down_peak': return [2 / 3 * (1 - s), s, 1 / 3 * (1 - s)];
    case 'inter_floor': return [0, 0, 1];
    case 'mixed': return [0.45, 0.45, 0.10];
    default: throw new Error(`unknown profile ${profile}`);
  }
}

/** Seeded uniform numbers in [0, 1) (mulberry32). */
export function randomStream(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export class LiveTraffic {
  constructor(building, { seed = 1, startS = 0, arrivalsPerMinute = 10, profile = 'mixed',
                          lobbyShare = 0.85 } = {}) {
    this.building = building;
    this._random = randomStream(seed);
    this._clock = startS;
    this._count = 0;
    this._left = this._exponential();    // expected calls left until the next call
    this.set({ arrivalsPerMinute, profile, lobbyShare });
  }

  /** Change any of the three settings; it holds from the time of the last `until`. */
  set({ arrivalsPerMinute = this.arrivalsPerMinute, profile = this.profile,
        lobbyShare = this.lobbyShare }) {
    if (!(arrivalsPerMinute >= 0 && arrivalsPerMinute < Infinity)) {
      throw new RangeError('arrivalsPerMinute must be >= 0');
    }
    if (!(lobbyShare >= 0 && lobbyShare <= 1)) throw new RangeError('lobbyShare must be from 0 to 1');
    this._shares = shares(profile, lobbyShare);
    Object.assign(this, { arrivalsPerMinute, profile, lobbyShare });
  }

  /** The calls from the last `until` up to time t: [{ request, draws }]. The objects are
   *  never changed, so several engines can get the same passengers. */
  until(t) {
    const out = [], rate = this.arrivalsPerMinute / 60;
    while (rate > 0 && this._clock + this._left / rate <= t) {
      this._clock += this._left / rate;
      this._left = this._exponential();
      const [src, dst] = this._floors();
      const request = Object.freeze({ id: `R${++this._count}`, timeS: this._clock, src, dst });
      out.push(Object.freeze({ request, draws: Object.freeze([this._normal(), this._normal()]) }));
    }
    if (t > this._clock) {
      this._left -= (t - this._clock) * rate;
      this._clock = t;
    }
    return out;
  }

  _exponential() {
    return -Math.log(1 - this._random());
  }

  _normal() {
    return Math.sqrt(2 * this._exponential()) * Math.cos(2 * Math.PI * this._random());
  }

  _choice(list) {
    return list[Math.floor(this._random() * list.length)];
  }

  _floors() {
    const { floors, lobby } = this.building;
    const others = floors.filter((f) => f !== lobby);
    const u = this._random(), [incoming, outgoing] = this._shares;
    for (let tries = 0; tries < 10000; tries++) {
      let src, dst;
      if (u < incoming) [src, dst] = [lobby, this._choice(others)];
      else if (u < incoming + outgoing) [src, dst] = [this._choice(others), lobby];
      else {
        const pool = this.profile === 'inter_floor' ? floors : others;   // lobby included only here
        src = this._choice(pool);
        dst = this._choice(pool.filter((f) => f !== src));
      }
      if (dst !== undefined && this.building.anyCarServes(src, dst)) return [src, dst];
    }
    throw new Error(`no car serves the calls of profile ${this.profile}`);
  }
}
