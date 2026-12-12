"""Random (Bernoulli) traffic on an 8 x 8 mesh with scattered tenants.

Runs the same setup with several seeds and prints per-tenant metrics, so you
can see how much results change from run to run. It also saves the grant
trace of the first run to grant_trace.csv.

Usage:  python3 demo_random_8x8.py            (round-robin)
        python3 demo_random_8x8.py oldest     (oldest-first)
"""

import sys

from tile import (Mesh, OldestFirstArbiter, RoundRobinArbiter,
                  bernoulli_traffic, random_allocation)

TENANT_SIZES = {"A": 16, "B": 16, "C": 16, "D": 16}
RATE = 0.2            # chance per cycle that a slice creates a message
WARMUP, END = 100, 600
SEEDS = range(5)


def run(seed, arbiter):
    # The allocation is fixed (seed 0); only the traffic changes per seed.
    rank_map = random_allocation(8, 8, TENANT_SIZES, seed=0)
    mesh = Mesh(8, 8, rank_map, bernoulli_traffic(rank_map, RATE, seed),
                arbiter=arbiter)
    mesh.run(END)
    return mesh


def main():
    arbiter = OldestFirstArbiter if sys.argv[1:] == ["oldest"] else RoundRobinArbiter
    print(f"Arbiter: {arbiter.__name__}; rate {RATE}; window {WARMUP}-{END}\n")
    print("seed tenant  offered  accepted  acc/slice  latency  NI wait")
    per_slice = {tenant: [] for tenant in TENANT_SIZES}
    for seed in SEEDS:
        mesh = run(seed, arbiter)
        if seed == SEEDS[0]:
            mesh.stats.write_grant_trace("grant_trace.csv")
        for tenant, m in mesh.summary(WARMUP, END).items():
            per_slice[tenant].append(m["accepted_per_slice"])
            print(f"{seed:4} {tenant:6} {m['offered']:8.3f} {m['accepted']:9.3f} "
                  f"{m['accepted_per_slice']:10.4f} {m['lat_avg']:8.2f} "
                  f"{m['src_queue_avg']:8.2f}")
    print("\nRun-to-run spread of accepted per slice:")
    for tenant, values in per_slice.items():
        print(f"  {tenant}: min {min(values):.4f}  max {max(values):.4f}")
    print("\nGrant trace of seed 0 saved to grant_trace.csv")


if __name__ == "__main__":
    main()
