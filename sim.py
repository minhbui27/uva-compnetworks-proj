"""Run one simulation from the command line.

Examples:
  python3 sim.py                                   # 8x8, RR, rate 0.5
  python3 sim.py --policy wvc --rate 0.6 --out tenants.csv --links links.csv
  python3 sim.py --alloc allocations/contiguous_4_12_16_32.txt
  python3 sim.py --tenants A=8,B=24 --pattern ring --trace grants.csv
  python3 sim.py --rate A=1.0,B=0.2,C=0.2,D=0.2   # per-tenant rates
"""

import argparse

from experiment import Config, run, tenant_csv_rows, write_csv, write_links
from tile import grid_text


def parse_map(text, cast):
    return {k: cast(v) for k, v in (item.split("=") for item in text.split(","))}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    d = Config()
    p.add_argument("--width", type=int, default=d.width)
    p.add_argument("--height", type=int, default=d.height)
    p.add_argument("--buf-depth", type=int, default=d.buf_depth)
    p.add_argument("--tenants", default="A=4,B=12,C=16,D=32",
                   help="tenant=slices,... (ignored with a grid file)")
    p.add_argument("--alloc", default="random", help='"random" or a grid file')
    p.add_argument("--alloc-seed", type=int, default=d.alloc_seed)
    p.add_argument("--pattern", default=d.pattern,
                   choices=["uniform", "ring", "rank0_to_last"])
    p.add_argument("--rate", default=str(d.rate),
                   help="probability per slice per cycle, or tenant=rate,...")
    p.add_argument("--seed", type=int, default=d.seed)
    p.add_argument("--policy", default=d.policy, choices=["rr", "oldest", "wvc"])
    p.add_argument("--vc-scope", default=d.vc_scope, choices=["tenant", "slice"])
    p.add_argument("--vc-period", type=int, default=d.vc_period)
    p.add_argument("--warmup", type=int, default=d.warmup)
    p.add_argument("--measure", type=int, default=d.measure)
    p.add_argument("--out", help="per-tenant CSV")
    p.add_argument("--links", help="per-link utilization CSV")
    p.add_argument("--trace", help="grant trace (RTL format)")
    p.add_argument("--show-grid", action="store_true", help="print the allocation")
    a = p.parse_args(argv)

    rate = parse_map(a.rate, float) if "=" in a.rate else float(a.rate)
    config = Config(width=a.width, height=a.height, buf_depth=a.buf_depth,
                    tenants=parse_map(a.tenants, int), allocation=a.alloc,
                    alloc_seed=a.alloc_seed, pattern=a.pattern, rate=rate,
                    seed=a.seed, policy=a.policy, vc_scope=a.vc_scope,
                    vc_period=a.vc_period, warmup=a.warmup, measure=a.measure,
                    record_grants=bool(a.trace))
    result = run(config)

    if a.show_grid:
        print(grid_text(result.rank_map, result.mesh.width, result.mesh.height), "\n")
    print(f"policy={config.policy} pattern={config.pattern} rate={a.rate} "
          f"window={config.warmup}..{config.warmup + config.measure}")
    print("tenant slices  offered  accepted  acc/slice  lat_avg  lat_p99  NI_wait")
    for r in result.rows:
        print(f"{r['tenant']:6} {r['slices']:6} {r['offered']:8.3f} {r['accepted']:9.3f} "
              f"{r['accepted_per_slice']:10.4f} {r['lat_avg'] or 0:8.2f} "
              f"{r['lat_p99'] or 0:8} {r['src_queue_avg'] or 0:8.1f}")
    f = result.fairness
    print(f"Jain {f['jain']:.4f}   min/max {f['min_max']:.3f}   "
          f"max deviation from mean {100 * f['max_dev']:.1f}%")

    if a.out:
        write_csv(a.out, tenant_csv_rows(result))
    if a.links:
        write_links(a.links, result.links)
    if a.trace:
        result.mesh.stats.write_rtl_trace(a.trace)


if __name__ == "__main__":
    main()
