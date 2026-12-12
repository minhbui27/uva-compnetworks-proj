"""cocotb tests for the synthesis wrappers (rtl/*_top.sv).

Each wrapper registers its inputs and outputs, so inputs driven during cycle
c show up on the output during cycle c + 2. Inputs change just after a
falling edge; outputs are sampled just after the next falling edge. Each test
runs only on its own wrapper build (run_tests.py selects it).
"""

import os
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, Timer

from tile import PORTS, RoundRobinArbiter, VirtualClockStamper

LATENCY = 2


async def start(dut, idle):
    """Clock SCLK, hold RST for 2 cycles with inputs idle, then release."""
    cocotb.start_soon(Clock(dut.SCLK, 10, unit="ns").start())
    for name, value in idle.items():
        getattr(dut, name).value = value
    dut.RST.value = 1
    await ClockCycles(dut.SCLK, 2)
    dut.RST.value = 0
    await FallingEdge(dut.SCLK)          # cycle 0 starts here


async def run_stream(dut, inputs, output):
    """Drive one dict of inputs per cycle; return the output seen each cycle."""
    seen = []
    for values in inputs:
        for name, value in values.items():
            getattr(dut, name).value = value
        await Timer(1, unit="ns")
        seen.append(int(getattr(dut, output).value))
        await FallingEdge(dut.SCLK)
    return seen


@cocotb.test()
async def test_rr_arbiter_top(dut):
    rng = random.Random(11)
    stim = [{"req": rng.randrange(32), "ready": int(rng.random() < 0.8)}
            for _ in range(3000)]
    await start(dut, {"req": 0, "ready": 0})
    seen = await run_stream(dut, stim + [{"req": 0, "ready": 0}] * LATENCY, "gnt")
    model = RoundRobinArbiter()
    for c, s in enumerate(stim):
        requests = {p: None for i, p in enumerate(PORTS) if s["req"] >> i & 1}
        expected = 0
        if requests and s["ready"]:
            port = model.choose("E", requests)
            model.granted("E", port)
            expected = 1 << PORTS.index(port)
        assert seen[c + LATENCY] == expected, \
            f"cycle {c}: req={s['req']:05b} ready={s['ready']} " \
            f"rtl={seen[c + LATENCY]:05b} python={expected:05b}"


@cocotb.test()
async def test_min_arbiter_top(dut):
    W = int(os.environ["W"])
    mask = (1 << W) - 1

    def earlier(a, b):
        return ((a - b) & mask) >> (W - 1) == 1

    rng = random.Random(12)
    stim = []
    for _ in range(3000):
        base = rng.randrange(1 << W)
        keys = [(base + rng.randrange(64)) & mask for _ in range(5)]
        stim.append({"req": rng.randrange(32), "keys": keys,
                     "ready": int(rng.random() < 0.9)})
    await start(dut, {"req": 0, "key": 0, "ready": 0})
    drive = [{"req": s["req"], "ready": s["ready"],
              "key": sum(k << (i * W) for i, k in enumerate(s["keys"]))} for s in stim]
    seen = await run_stream(dut, drive + [{"req": 0, "ready": 0}] * LATENCY, "gnt")
    for c, s in enumerate(stim):
        best = None
        for i in range(5):
            if s["req"] >> i & 1 and (best is None or earlier(s["keys"][i], s["keys"][best])):
                best = i
        expected = (1 << best) if (best is not None and s["ready"]) else 0
        assert seen[c + LATENCY] == expected, \
            f"cycle {c}: rtl={seen[c + LATENCY]:05b} expected={expected:05b}"


@cocotb.test()
async def test_vc_stamper_top(dut):
    """Matches tile.VirtualClockStamper(scope="slice"), C = 8.
    NOW_STEP = 4: one tenant with 4 slices (scale 4, increment 32).
    NOW_STEP = 96: tenants 4/12/16/32 as in the experiments (scale 96,
    increment 768) -- the hardcoded synthesis file."""
    step = int(os.environ["NOW_STEP"])
    mix = {"A": 4} if step == 4 else {"A": 4, "B": 12, "C": 16, "D": 32}
    model = VirtualClockStamper(mix, scope="slice", period=8)
    assert model.scale == step, (model.scale, step)
    incr = model.increment["A"]
    rng = random.Random(13)
    stim = [{"fire": int(rng.random() < 0.3), "clear": 0, "incr": incr}
            for _ in range(3000)]
    await start(dut, {"fire": 0, "clear": 0, "incr": incr})
    seen = await run_stream(dut, stim + [{"fire": 0}] * LATENCY, "stamp")
    checked = 0
    for c, s in enumerate(stim):
        if s["fire"]:
            expected = model.stamp("A", (0, 0), c + 1)   # stamper sees it in c + 1
            assert seen[c + LATENCY] == expected, \
                f"cycle {c}: rtl={seen[c + LATENCY]} python={expected}"
            checked += 1
    assert checked > 800
