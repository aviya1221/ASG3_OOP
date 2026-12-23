// Python arithmetic that JavaScript does differently. Every allocation must equal the
// Python run (NFR-10), so these follow CPython 3.13 bit for bit.

/** round(x): halves go to the even neighbour (Math.round sends them up). */
export function pyRound(x) {
  const low = Math.floor(x), diff = x - low;
  if (diff < 0.5) return low + 0;                  // + 0 turns -0 into 0
  if (diff > 0.5) return low + 1;
  return (low % 2 === 0 ? low : low + 1) + 0;
}

/** sum(values) of floats: compensated since Python 3.12. */
export function pySum(values) {
  let s = 0, c = 0;
  for (const x of values) {
    const t = s + x;
    c += Math.abs(s) >= Math.abs(x) ? (s - t) + x : (x - t) + s;
    s = t;
  }
  return s + c;
}

/** a // b for positive floats. */
export function floorDiv(a, b) {
  return Math.round((a - (a % b)) / b);
}
