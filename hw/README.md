# RTL: arbiters and WVC stamper

Three small synthesizable SystemVerilog blocks that mirror the Python model
in `../tile.py`, plus cocotb tests that check them against it.

| File | Module | Mirrors (tile.py) | State |
|---|---|---|---|
| `rtl/rr_arbiter.sv` | `rr_arbiter #(N=5)` | `RoundRobinArbiter` | pointer, $clog2(N) flops |
| `rtl/min_arbiter.sv` + `rtl/min_node.sv` | `min_arbiter #(W=16)` | `WVCArbiter` (key = stamp) and `OldestFirstArbiter` (key = inject time) | none (combinational) |
| `rtl/vc_stamper.sv` | `vc_stamper #(W=32, NOW_STEP=1)` | `VirtualClockStamper(scope="slice")` | `now`, `VC`: 2 × W flops |

One arbiter instance serves one router output port (a router has five).
Input index order everywhere: 0 = N, 1 = E, 2 = S, 3 = W, 4 = L.

## Interfaces

```
rr_arbiter : clk, rst, req[N], ready      -> gnt[N] (one-hot or 0)
min_arbiter:           req[5], key[5*W], ready -> gnt[5]
vc_stamper : clk, rst, incr[W], fire, clear -> stamp[W], now[W]
```

* `ready` = start-of-cycle credit (downstream FIFO / NI has space). No grant
  and no state change when it is low.
* Grants are combinational (decide phase); state updates on the rising edge
  (commit phase), matching the simulator's two-phase cycle.
* `vc_stamper`: drive `fire` in the cycle a packet enters the router and put
  `stamp` (same cycle) in the packet. `incr` = C·S/w, programmed per tenant.
  `NOW_STEP` = S (time units per cycle). `clear` sets VC to `now` (frame reset).

## Synthesis files (use these)

`synth/` has one self-contained file per synthesis target: every module it
needs is inside, all widths are hardcoded, no parameters. Read just that one
file and set the top module.

| File | Top module | What |
|---|---|---|
| `synth/rr_arbiter_top.sv` | `rr_arbiter_top` | round-robin baseline, 5 inputs |
| `synth/min_arbiter_w16_top.sv` | `min_arbiter_w16_top` | WVC router arbiter, 16-bit stamps |
| `synth/min_arbiter_w32_top.sv` | `min_arbiter_w32_top` | WVC router arbiter, 32-bit stamps |
| `synth/vc_stamper_top.sv` | `vc_stamper_top` | WVC NI stamper, 32-bit, now += 96/cycle |

Clock `SCLK`, synchronous active-high reset `RST`, inputs and outputs
registered (2-cycle latency). Each file is tested against the Python model
(`run_tests.py`, "synth_*" builds).

## Synthesis tops (parameterized versions)

Use these wrappers as synthesis top modules: clock `SCLK`, synchronous
active-high reset `RST`, every input and output registered (flop -> logic ->
flop, so timing reports compare fairly). Latency is 2 cycles.

| Top | Files (all in `rtl/`) | Parameters |
|---|---|---|
| `rr_arbiter_top` | `rr_arbiter.sv`, `rr_arbiter_top.sv` | `N = 5` |
| `min_arbiter_top` | `min_arbiter.sv`, `min_node.sv`, `min_arbiter_top.sv` | `W = 16` / `32` |
| `vc_stamper_top` | `vc_stamper.sv`, `vc_stamper_top.sv` | `W = 32`, `NOW_STEP = 96` |

The wrapper registers are included in the reported area; they are the same
kind of boundary for all three, but subtract them (or compare the inner
module's cells) if you want arbiter logic only. Tested by `tb/test_tops.py`.

## Differences from the Python model

1. **Tie-break:** equal keys go to the lower input index. tile.py breaks ties by
   inject_cycle, then pid. Only exactly equal keys are affected.
2. **Clock scope:** the stamper is one clock per NI (`scope="slice"`). The
   per-tenant shared clock would need the tenant's NIs to share a counter.
3. **Wrap-around:** keys and clocks are W-bit and compared modulo 2^W, which is
   correct only while compared values are less than 2^(W-1) apart. Python's
   stamps are unbounded. See "Choosing W".

## Choosing W

Measured in the simulator (8×8, tenants 4/12/16/32, C = 8, 11k cycles,
S = lcm(weights) = 96 units per cycle):

| scenario | max VC lead over `now` | max stamp gap between competing packets |
|---|---|---|
| all saturated, tenant clock | 21,622 cycles (22 bits) | 201 cycles (16 bits) |
| all saturated, slice clock | 21,456 cycles (22 bits) | 584 cycles (17 bits) |
| A floods, tenant clock | 38,486 cycles (23 bits) | 31,942 cycles (23 bits) |
| A floods, slice clock | 50,040 cycles (24 bits) | 43,908 cycles (24 bits) |

The lead of a saturated tenant's clock over real time **grows linearly
forever** (≈ 2–4.5 cycles per cycle here), so any fixed W eventually wraps and
the comparison breaks (a far-ahead tenant suddenly looks early). With W = 32
and S = 96 that happens after roughly 5–10 million cycles. A real design needs
a periodic reset of the clocks (`clear`, e.g. once per frame as PVC does), and
W sized for the frame length. S also costs bits: weights whose lcm is small
(e.g. powers of two) need fewer.

## Run the tests

cocotb is installed in oss-cad-suite's Python, not the system one:

```sh
export PATH=$HOME/oss-cad-suite/bin:$HOME/oss-cad-suite/py3bin:$PATH
python3 hw/run_tests.py            # from network_tile_v3/  (≈ 10 s)
```

Builds each (module, parameters) pair with Icarus Verilog in `hw/sim_build/`
and prints a pass count per build. Tests:

| Test | What it checks |
|---|---|
| `test_rr_arbiter.test_directed` | hand-written cases: N/W/L order, W–L alternation, ready = 0 holds the pointer, reset |
| `test_rr_arbiter.test_random_vs_python` | 5000 random cycles, grant-by-grant against `tile.RoundRobinArbiter` |
| `test_min_arbiter.test_directed` | single requester, smallest key wins, ties, wrap-around, ready = 0, no requests |
| `test_min_arbiter.test_random_vs_reference` | 20000 vectors (clustered keys, near-wrap bases) against a modular reference; run at W = 16 and W = 8 |
| `test_min_arbiter.test_random_vs_python_policies` | 5000 vectors against `tile.WVCArbiter` and `tile.OldestFirstArbiter` |
| `test_vc_stamper.test_directed` | the formula step by step: back-to-back sends, idle (no banked credit), clear, changing incr |
| `test_vc_stamper.test_random_vs_python` | 3000 cycles, every stamp equal to `tile.VirtualClockStamper(scope="slice")` |
| `test_vc_stamper.test_wraparound` | W = 8: 4000 cycles (~15 counter wraps), stamps equal Python's modulo 256 |

Planted-bug check (done once, by hand): each of these RTL bugs makes at least
one test fail — RR pointer set to the winner, RR pointer moving while blocked,
RR without wrap-around, unsigned instead of modular compare, ties to the
higher index, stamper without `max(now, VC)`.

All modules lint clean with `verilator --lint-only -Wall` and synthesize with
Yosys (`synth; check -assert`).
