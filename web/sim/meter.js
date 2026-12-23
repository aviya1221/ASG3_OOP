// Frame rate over the last frames.
export class FrameMeter {
  constructor(size = 240) {
    this.size = size;
    this.reset();
  }

  reset() {
    this._frames = [];
  }

  /** @param frameMs time since the last frame, workMs: time this page needed for the frame */
  add(frameMs, workMs) {
    this._frames.push([frameMs, workMs]);
    if (this._frames.length > this.size) this._frames.shift();
  }

  report() {
    const n = this._frames.length;
    if (!n) return { frames: 0, fps: 0, slowestMs: 0, workMs: 0 };
    const sum = (k) => this._frames.reduce((a, f) => a + f[k], 0);
    return { frames: n, fps: 1000 * n / Math.max(sum(0), 1e-9),
             slowestMs: Math.max(...this._frames.map((f) => f[0])), workMs: sum(1) / n };
  }
}
