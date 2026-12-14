"""Run the evaluation suites in parallel and write CSVs to results/.

  python3 run_experiments.py              # all suites
  python3 run_experiments.py parking sweep
  python3 run_experiments.py --quick      # short windows, for a smoke test

Suites
  parking    multi-tenant parking lot on a 4x4 mesh (micro-benchmark)
  sweep      8x8, tenants 4/12/16/32, uniform traffic, offered-rate sweep,
             RR / oldest / WVC on 5 random allocations + contiguous reference
  aggressor  one tenant floods (rate 1.0) while the others offer 0.2
  period     WVC sensitivity to C (vc_period) and clock scope, rate 0.6
  scaling    mesh size 4x4 .. 16x16, same 4-tenant mix scaled, saturated
             (memory-heavy: run it on its own with --workers 3)
"""

import os
import sys
import time
from dataclasses import replace
from multiprocessing import Pool

from experiment import Config, run, tenant_csv_rows, write_csv

CONTIGUOUS = "allocations/contiguous_4_12_16_32.txt"
ALLOC_SEEDS = range(5)
RATES = [0.05, 0.1, 0.2, 0.3, 0.35, 0.4, 0.45, 0.5, 0.6, 0.8, 1.0]
PARKING_GRID_EQUAL = """
A0 B0 C0 .
.  .  .  A1
.  .  .  B1
.  .  .  C1
"""
# Same flows, but B rents two extra (idle) slices: weight 4 vs 2 and 2.
PARKING_GRID_B4 = """
A0 B0 C0 .
B1 B2 .  A1
.  .  .  B3
.  .  .  C1
"""


def _job(args):
    suite, config, extra = args
    result = run(config)
    rows = tenant_csv_rows(result, {"suite": suite, **extra,
                                    **{f"fair_{k}": v for k, v in result.fairness.items()}})
    return suite, rows


def parking_jobs(base):
    os.makedirs("results/grids", exist_ok=True)
    jobs = []
    for name, grid in (("equal", PARKING_GRID_EQUAL), ("B_weight4", PARKING_GRID_B4)):
        path = f"results/grids/parking_{name}.txt"
        with open(path, "w") as handle:
            handle.write(grid.strip() + "\n")
        for policy, scope in (("rr", "tenant"), ("oldest", "tenant"),
                              ("wvc", "tenant"), ("wvc", "slice")):
            cfg = replace(base, allocation=path, pattern="rank0_to_last", rate=1.0,
                          policy=policy, vc_scope=scope)
            label = f"WVC ({scope} clock)" if policy == "wvc" else policy
            jobs.append(("parking", cfg, {"scenario": name, "label": label}))
    return jobs


def sweep_jobs(base):
    jobs = []
    for rate in RATES:
        for policy in ("rr", "oldest", "wvc"):
            for s in ALLOC_SEEDS:
                cfg = replace(base, policy=policy, rate=rate, alloc_seed=s, seed=100 + s)
                jobs.append(("sweep", cfg, {"layout": "fragmented", "label": policy}))
        for policy in ("rr", "wvc"):
            for s in ALLOC_SEEDS:     # one layout, 5 traffic seeds
                cfg = replace(base, policy=policy, rate=rate, allocation=CONTIGUOUS,
                              seed=100 + s)
                jobs.append(("sweep", cfg, {"layout": "contiguous",
                                            "label": f"{policy} contiguous"}))
    return jobs


def aggressor_jobs(base):
    jobs = []
    for aggressor in ("A", "D"):
        rate = {t: (1.0 if t == aggressor else 0.2) for t in base.tenants}
        for policy in ("rr", "oldest", "wvc"):
            for s in ALLOC_SEEDS:
                cfg = replace(base, policy=policy, rate=rate, alloc_seed=s, seed=100 + s)
                jobs.append(("aggressor", cfg, {"aggressor": aggressor, "label": policy}))
    return jobs


def period_jobs(base):
    jobs = []
    for period in (1, 2, 4, 8, 16, 64):
        for scope in ("tenant", "slice"):
            for s in ALLOC_SEEDS:
                cfg = replace(base, policy="wvc", rate=0.6, vc_period=period,
                              vc_scope=scope, alloc_seed=s, seed=100 + s)
                jobs.append(("period", cfg, {"label": f"wvc {scope}"}))
    for s in ALLOC_SEEDS:                 # RR reference at the same load
        cfg = replace(base, policy="rr", rate=0.6, alloc_seed=s, seed=100 + s)
        jobs.append(("period", cfg, {"label": "rr"}))
    return jobs


SCALING_SIZES = [4, 6, 8, 10, 12, 16]
SCALING_MIX = {"A": 1, "B": 3, "C": 4, "D": 8}      # sixteenths of the mesh


def scaling_tenants(n):
    """Split n*n tiles in the ratio 1:3:4:8 (exact for n divisible by 4)."""
    tiles = n * n
    sizes = {t: max(1, round(tiles * share / 16)) for t, share in SCALING_MIX.items()}
    sizes["D"] += tiles - sum(sizes.values())         # absorb rounding
    return sizes


def scaling_jobs(base):
    jobs = []
    for n in sorted(SCALING_SIZES, reverse=True):     # biggest first
        tenants = scaling_tenants(n)
        for policy in ("rr", "oldest", "wvc"):
            for s in ALLOC_SEEDS:
                cfg = replace(base, width=n, height=n, tenants=tenants, rate=1.0,
                              policy=policy, alloc_seed=s, seed=100 + s)
                jobs.append(("scaling", cfg, {"label": policy, "mesh": n,
                                              "tiles": n * n}))
    return jobs


SUITES = {"parking": parking_jobs, "sweep": sweep_jobs,
          "aggressor": aggressor_jobs, "period": period_jobs,
          "scaling": scaling_jobs}


def row_key(r):
    """Total order, so a rerun writes byte-identical CSVs (workers finish in any order)."""
    main = tuple(str(r[k]) for k in ("label", "rate", "alloc_seed", "seed", "tenant"))
    return main + tuple(str(r[k]) for k in sorted(r))


def main(argv):
    quick = "--quick" in argv
    workers = os.cpu_count() or 1
    if "--workers" in argv:
        workers = int(argv[argv.index("--workers") + 1])
        argv = [a for i, a in enumerate(argv)
                if a != "--workers" and argv[i - 1] != "--workers"]
    names = [a for a in argv if not a.startswith("--")] or [
        n for n in SUITES if n != "scaling"]
    base = Config(warmup=200, measure=2000) if quick else Config()
    jobs = [job for name in names for job in SUITES[name](base)]
    os.makedirs("results", exist_ok=True)
    print(f"{len(jobs)} runs, suites: {', '.join(names)}"
          f"{' (quick)' if quick else ''}", flush=True)
    started = time.time()
    collected = {name: [] for name in names}
    with Pool(min(len(jobs), workers)) as pool:
        for i, (suite, rows) in enumerate(pool.imap_unordered(_job, jobs, chunksize=1), 1):
            collected[suite].extend(rows)
            if i % 20 == 0 or i == len(jobs):
                print(f"  {i}/{len(jobs)} done, {time.time() - started:.0f}s", flush=True)
    for suite, rows in collected.items():
        rows.sort(key=row_key)
        path = f"results/{suite}{'_quick' if quick else ''}.csv"
        write_csv(path, rows)
        print(f"wrote {path} ({len(rows)} rows)")


if __name__ == "__main__":
    main(sys.argv[1:])
