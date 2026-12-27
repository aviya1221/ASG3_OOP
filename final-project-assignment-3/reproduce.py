"""Station 2: do we get the published numbers? DCS and ETDQ, all 54 scenarios, 2 of 20 repetitions."""
import os
from collections import defaultdict
from multiprocessing import Pool

from bench import SCENARIOS, key, published, run

CONTROLLERS = ("DCS", "ETDQ")
SAMPLE_REPS = (0, 1)
METRICS = ("RT900", "R600", "completed", "n")


def job(args):
    return key(*args), run(*args)


def main():
    jobs = [(b, s, rep, c) for b, s in SCENARIOS for rep in SAMPLE_REPS for c in CONTROLLERS]
    paper = published()
    with Pool(max(1, (os.cpu_count() or 2) - 2)) as pool:
        ours = dict(pool.imap_unordered(job, jobs, chunksize=2))
    worst = {m: max(abs(ours[k][m] - paper[k][m]) for k in ours) for m in METRICS}
    print(f"{len(ours)} runs compared; largest difference:", worst)

    mean = defaultdict(list)
    for (building, pattern, load, _, c), r in ours.items():
        if load == 1.0:
            k = (building, pattern, c)
            mean[k].append((paper[building, pattern, load, _, c]["RT900"], r["RT900"]))
    print("\nTime to destination (RT900, s) at load 1.0, mean of the sampled repetitions")
    print(f"{'':22}{'paper':>9}{'our run':>9}")
    for k in sorted(mean):
        p, o = zip(*mean[k])
        print(f"{k[0]} {k[1]:10}{k[2]:8}{sum(p) / len(p):9.3f}{sum(o) / len(o):9.3f}")


if __name__ == "__main__":
    main()
