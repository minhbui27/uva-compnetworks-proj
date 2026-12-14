# Arbitration Policies for Multi-Tenant Fairness in On-Chip Interconnection Networks

Artifact for the UVA Computer Networks course project by Minh Bui and
Gordina Hodibert. The report is in [`report/main.pdf`](report/main.pdf).

In the Sharing Architecture, cloud tenants rent sub-core *slices* that can be
scattered across a 2D mesh. Tenants never talk to each other, but their
packets share routers. We compare three router arbitration policies:
round-robin (RR), oldest-first (age), and weighted virtual clock (WVC), where
the network interface stamps each packet with
`VC ← max(now, VC) + C / w` (w = slices rented) and routers grant the
smallest stamp.

The artifact has two parts:

1. **A cycle-level Python simulator** with an evaluation harness that
   produces every result plot and number in Sec. VI of the report
   (`figures/`, `results/`).
2. **SystemVerilog RTL** for the RR arbiter, the WVC min-stamp arbiter and
   the WVC stamper, verified against the Python model with cocotb (`hw/`).
3. **The report** (`report/`): LaTeX source, bibliography, and PDF.

## Repository layout

| Path | Contents |
|---|---|
| `tile.py` | The simulator: traffic generators, network interface, router, arbiters (`rr`, `oldest`, `wvc`), WVC stamper, statistics |
| `experiment.py` | `Config` (every experiment parameter) → `run()` → per-tenant rows and fairness metrics |
| `sim.py` | Command line for a single run (`python3 sim.py --help`) |
| `run_experiments.py` | All evaluation suites, run in parallel → `results/*.csv` |
| `plots.py` | `results/*.csv` → `figures/*.png` and `results/summary.md` |
| `test_tile.py` | 33 simulator tests, including the acceptance tests (XY paths, zero-load latency, conservation, parking lot) |
| `reproduce.sh` | Runs everything above in order |
| `allocations/` | Contiguous reference allocation (grid file) |
| `results/` | The CSVs and summary tables used in the report |
| `figures/` | Evaluation plots written by `plots.py` |
| `figures/report/` | Report diagrams (draw.io/SVG sources) and place-and-route screenshots |
| `figures/slides/` | Scripts that generate the diagrams (`python3 fig_*.py`) |
| `report/` | Report source (`main.tex`, `refs.bib`); build with `make` (needs `pdflatex` and `bibtex`) |
| `hw/` | RTL (`rtl/`), self-contained synthesis files (`synth/`), cocotb tests (`tb/`), `run_tests.py`; details in [`hw/README.md`](hw/README.md) |
| `docs/simulator.md` | Simulator reference: classes, timing rules, metrics |
| `docs/related_work.md` | Literature baselines and the numbers we compare against |

## Requirements

| Needed for | Install | Tested with |
|---|---|---|
| Simulator, tests, experiments | Python ≥ 3.9 (standard library only) | Python 3.14, Linux |
| `plots.py` | `pip install matplotlib` | matplotlib 3.10 |
| RTL tests (optional) | cocotb ≥ 2.0 and Icarus Verilog ≥ 12, both included in [oss-cad-suite](https://github.com/YosysHQ/oss-cad-suite-build) | cocotb 2.1, Icarus 14 |
| Yosys check (optional) | included in oss-cad-suite | Yosys 0.69 |

To install oss-cad-suite, download the archive for your platform from its
[releases page](https://github.com/YosysHQ/oss-cad-suite-build/releases/latest),
unpack it into your home directory, and put it on your `PATH`:

```sh
tar -xzf oss-cad-suite-linux-x64-*.tgz -C $HOME
export PATH=$HOME/oss-cad-suite/bin:$HOME/oss-cad-suite/py3bin:$PATH
python3 -c "import cocotb; print(cocotb.__version__)"   # should print 2.x
iverilog -V | head -1
```

Instead of oss-cad-suite, you can also use `pip install cocotb` together with
Icarus from your package manager (`sudo apt install iverilog`; Ubuntu 24.04
or newer ships version 12). `reproduce.sh` skips the RTL tests if it cannot
find cocotb and `iverilog`.

The full evaluation runs on all cores; the scaling suite needs about 750 MB
of memory per worker.

## Getting started (≈ 5 minutes)

```sh
git clone https://github.com/minhbui27/uva-compnetworks-proj.git
cd uva-compnetworks-proj

python3 tile.py                   # one packet (0,0) -> (3,3): "received at 7"
python3 -m unittest test_tile     # 33 tests, ends with "OK"
python3 sim.py --policy wvc --rate 1.0     # one 8x8 run, prints per-tenant table
./reproduce.sh --quick            # everything, short windows (~3 min)
```

`--quick` writes `results/*_quick.csv`, `results/summary_quick.md` and
`figures/quick/`, so it
never overwrites the report's data. Its numbers are noisier but show the same
trends.

## Reproducing the report

`./reproduce.sh` runs every step below. It uses one worker per core; on a
machine with little free memory, limit it with `WORKERS=4 ./reproduce.sh`. Times are wall-clock on a 16-core
machine. All runs are seeded and rows are written in a fixed order, so a rerun
reproduces the committed `results/*.csv` byte for byte.

| Step | Command | Time | Output |
|---|---|---|---|
| 1. Tests | `python3 -m unittest test_tile` | 5 s | `OK` (33 tests) |
| 2. Main suites | `python3 run_experiments.py` | 9 min | `results/{parking,sweep,aggressor,period}.csv` |
| 3. Scaling suite | `python3 run_experiments.py scaling --workers 3` | 7 min | `results/scaling.csv` |
| 4. Figures, tables | `python3 plots.py` | 20 s | `figures/*.png`, `results/summary.md` |
| 5. RTL tests | `python3 hw/run_tests.py` | 10 s | `TOTAL: 18/18 passed` |

### Report figure / claim → artifact

| Report item | Suite | Artifact output | Expected result |
|---|---|---|---|
| Sec. VI-A, Figs. 7–8: parking lot | `parking` | `figures/1_parking_lot.png`, summary "Parking lot" | RR 0.25 / 0.25 / 0.50; oldest 0.53 / 0.26 / 0.21; WVC 0.333 each; with B at 4 slices, WVC (tenant clock) 0.25 / 0.50 / 0.25 |
| Sec. VI-B, Fig. 9: fairness vs load (8×8) | `sweep` | `figures/3_fairness_vs_load.png`, summary "8×8 sweep" | Saturated min/max: RR 0.81, oldest 0.81, WVC 1.00 |
| Sec. VI-B, Fig. 10: throughput and latency | `sweep` | `figures/4_throughput_latency.png` | Throughput/slice RR 0.343, oldest 0.358, WVC 0.359; worst p99 RR 121, WVC 54 cycles |
| Sec. VI-C, Fig. 11: mesh-size scaling | `scaling` | `figures/7_scaling.png`, summary "Mesh-size scaling" | WVC 1.00 from 8×8 up; 16×16 p99 RR 750, WVC 102 cycles |
| Sec. VI-D: sensitivity to C | `period` | `figures/6_wvc_period.png`, summary "WVC period sweep" | C = 1–2: ≈ 0.81; C ≥ 4: ≥ 0.996 |
| Sec. VII-A: RTL matches the model | — | `hw/run_tests.py` | 18/18 builds pass |

The suites also produce results that the report does not show: per-tenant
throughput vs load (`2_per_tenant_throughput.png`), a noisy-neighbour test
(`aggressor` suite, `5_aggressor.png`), the contiguous reference allocation
(`sweep` rows labelled `contiguous`), and Jain's index (in every CSV).

## Running your own experiments

Every parameter is a field of `experiment.Config` (mesh size, tenants and
slice counts, allocation seed or grid file, traffic pattern and rate,
policy, WVC period `C` and clock scope, warm-up and measurement windows).

```sh
python3 sim.py --policy rr  --rate 0.6 --out tenants.csv --links links.csv
python3 sim.py --policy wvc --rate 1.0 --alloc allocations/contiguous_4_12_16_32.txt --show-grid
python3 sim.py --policy oldest --tenants A=8,B=24 --pattern ring
```

```python
from experiment import Config, run
r = run(Config(width=8, height=8, policy="wvc", rate=1.0))
print(r.fairness)          # {'jain': ..., 'min_max': ..., 'max_dev': ...}
```

A new arbitration policy is a subclass of `tile.Arbiter` with `choose()`
(and `granted()` if it keeps state), registered in `tile.ARBITERS`.

## Hardware

```sh
export PATH=$HOME/oss-cad-suite/bin:$HOME/oss-cad-suite/py3bin:$PATH
python3 hw/run_tests.py
```

This runs 18 cocotb builds with Icarus. They compare each RTL block,
grant by grant and stamp by stamp, against the Python classes in `tile.py`.
They cover random and directed tests, wrap-around at 8-bit widths, and the
synthesis wrappers. `hw/synth/` has one self-contained, unparameterized file
per synthesis target, with registered I/O, clock `SCLK` and synchronous
reset `RST`.

The report's gate counts, layout sizes, and f_max (Table II) come from
Cadence Genus and place-and-route in the TSMC 65 nm PDK; screenshots are in
`figures/report/pnr_*.png`. The PDK and the flow scripts are under NDA and
are not included. Any standard-cell flow can synthesize `hw/synth/*.sv`, and
Yosys can for a technology-independent check:

```sh
yosys -p "read_verilog -sv hw/synth/min_arbiter_w16_top.sv; synth -top min_arbiter_w16_top; stat"
```

## Limitations of the artifact

* Single-flit packets, no virtual channels, XY routing only, and synthetic
  Bernoulli traffic without request/response dependencies.
* Python stamps are unbounded. The RTL uses W-bit modular stamps, and a
  frame reset (`clear` input) is provided but not evaluated
  (see `hw/README.md`, "Choosing W").
* The WVC `tenant` clock scope is idealized: one counter shared by all of a
  tenant's NIs. The `slice` scope (one clock per NI) matches the RTL.
