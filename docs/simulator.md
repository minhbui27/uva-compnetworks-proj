# Simulator reference (`tile.py`)

Cycle-level model of a multi-tenant 2D mesh network. Standard-library
Python 3.9+, no extra packages.

## Files

| File | What it is |
|---|---|
| `tile.py` | The simulator (all classes) |
| `experiment.py` | `Config` (every parameter) -> `run()` -> per-tenant rows, fairness, CSV helpers |
| `sim.py` | Command line for one run (`--help`) |
| `run_experiments.py` | All evaluation suites in parallel -> `results/*.csv` |
| `plots.py` | Figures (`figures/*.png`) and key-number tables (`results/summary.md`) |
| `allocations/` | Allocation grid files (contiguous reference) |
| `docs/related_work.md` | Literature baselines with citations |
| `test_tile.py` | 33 automatic checks, including the spec acceptance tests |
| `demo_contention.py` | Two sources compete for one destination on a 4x4 mesh |
| `demo_random_8x8.py` | Random traffic on an 8x8 mesh, several seeds, per-tenant stats |

## How to run (inside this folder)

```sh
python3 tile.py                     # one packet, (0,0) -> (3,3), arrives at 7
python3 -m unittest -v test_tile    # all checks; should end with "OK"
python3 demo_contention.py
python3 demo_random_8x8.py          # round-robin
python3 demo_random_8x8.py oldest   # same traffic, oldest-first arbiter
python3 sim.py --policy wvc --rate 0.6 --out tenants.csv --links links.csv
python3 run_experiments.py          # full evaluation (~8 min on 16 cores)
python3 run_experiments.py --quick  # short windows, ~1.5 min
python3 run_experiments.py scaling --workers 3   # mesh 4x4..16x16, ~7 min, ~750 MB/worker
python3 plots.py                    # figures/ and results/summary.md
```

`demo_random_8x8.py` also writes `grant_trace.csv` (one row per grant).

## What is in tile.py

- `TrafficEvent` / `Packet`: a message request (by tenant rank) and the packet
  in the network. `Packet` keeps `gen_cycle` (created) and `inject_cycle`
  (entered the router), so NI waiting time is `inject_cycle - gen_cycle`.
- `TrafficGenerator`: fixed hand-written schedule (used by tests).
- `BernoulliTraffic`: each cycle, with probability `rate`, makes one message to
  a random rank of the same tenant. Seeded, so runs are repeatable.
  `bernoulli_traffic(rank_map, rate, seed)` builds one per slice.
- `random_allocation(width, height, sizes, seed)`: scatters tenants' slices.
- `Arbiter` interface with `RoundRobinArbiter` (default) and
  `OldestFirstArbiter`. Pick one with `Mesh(..., arbiter=OldestFirstArbiter)`.
  `WVCArbiter` is described below. A new policy is a new subclass with `choose()` and,
  if it keeps state, `granted()`.
- `NetworkInterface`: (tenant, rank) -> (x, y) table, injection queue, and a
  bounded inbound FIFO (`ni_depth`, default 4). The compute stub removes one
  inbound packet every `consume_interval` cycles (default 1). When the
  inbound FIFO is full the router holds the packet.
- `Router`: N/E/S/W/L input FIFOs (default depth 4), XY routing, one arbiter.
- `Tile`: traffic generator + NI + router + clock.
- `Stats`: raw records (`generated`, `injected`, `delivered`, `grants`),
  `summary(start, end)` and `write_grant_trace(path)`.
- `Mesh`: builds and connects the tiles and runs the shared clock.
  `mesh.summary(start, end)` gives per-tenant metrics for that window.

## Per-tenant metrics (`mesh.summary`)

For the measure window of cycles `start` .. `end-1`:

- `slices`: slices the tenant rents
- `offered`: messages generated per cycle
- `accepted`: messages delivered per cycle
- `accepted_per_slice`: `accepted / slices` (the core fairness metric)
- `avg_latency`: average network time, arrival - injection
- `src_queue_avg`: average NI wait, injection - generation (over packets
  injected in the window)

## Timing rules

Each `Mesh.step()`:
1. Each NI's compute stub consumes an inbound packet (if it's its cycle),
   the generator creates messages, and the NI injects at most one packet.
2. Every router picks winners from the same unchanged state (one packet per
   output per cycle; only FIFO heads compete; full receivers block).
3. Winners move; each grant is logged in order; the clock advances.

So a packet crosses at most one link per cycle; local delivery takes one more
cycle (6 hops + delivery = arrival at cycle 7 in the corner example). A FIFO
that starts the cycle full cannot accept a packet that cycle.

## Added in v3

- `Packet.stamp`; `VirtualClockStamper` (NI side: `VC <- max(now, VC) + C/w_j`,
  integer stamps, `scope="tenant"` shared clock or `"slice"` per-NI clock);
  `WVCArbiter` (smallest stamp, then oldest, then pid). `ARBITERS` maps
  `rr` / `oldest` / `wvc` to classes.
- Traffic patterns `uniform`, `ring`, `rank0_to_last`; per-tenant rates.
- Allocation grid files: `parse_grid`, `load_grid`, `grid_text`.
- Metrics: `lat_p99`, `lat_total_avg` (generation to arrival), `ni_backlog`,
  per-link utilization, Jain's index / min-max / max deviation.
- `Stats.write_rtl_trace`: `cycle,router_x,router_y,out_port,in_port,pid,tenant`.
  `Mesh(record_grants=False)` saves memory on long runs.

## Modelling conventions

- Cycle order: the NI injects before routers decide, so a packet can move in
  the cycle it is injected.
- pids are assigned in tile order (y, then x).
- WVC clock scope: `scope="tenant"` (one shared clock per tenant) is an
  idealization that needs the tenant's NIs to share a counter;
  `scope="slice"` (one clock per NI) is what the RTL stamper implements.
- Not modelled: multi-flit packets, virtual channels, request/response
  dependencies, and stamp wrap-around (Python stamps are unbounded).
