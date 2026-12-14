"""cocotb tests for rtl/vc_stamper.sv.

Each cycle: inputs change after a falling edge, `stamp` (combinational) is
read 1 ns later, and VC / now update at the next rising edge. The build
parameters W and NOW_STEP come from environment variables set by
run_tests.py; each test checks it is running on the build it expects.
"""

import os
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, Timer

from tile import VirtualClockStamper

W = int(os.environ.get("W", "32"))
NOW_STEP = int(os.environ.get("NOW_STEP", "1"))
MASK = (1 << W) - 1


async def reset(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.rst.value, dut.fire.value, dut.clear.value, dut.incr.value = 1, 0, 0, 0
    await ClockCycles(dut.clk, 2)
    dut.rst.value = 0
    await FallingEdge(dut.clk)          # cycle 0 starts here


async def cycle(dut, fire=0, clear=0, incr=None):
    """Drive one cycle; return the stamp the RTL offers this cycle."""
    if incr is not None:
        dut.incr.value = incr
    dut.fire.value, dut.clear.value = fire, clear
    await Timer(1, unit="ns")
    stamp = int(dut.stamp.value)
    await FallingEdge(dut.clk)
    return stamp


def need(w, step):
    assert (W, NOW_STEP) == (w, step), \
        f"test expects W={w}, NOW_STEP={step}; build has W={W}, NOW_STEP={NOW_STEP}"


@cocotb.test()
async def test_directed(dut):
    """W = 32, NOW_STEP = 1 (stamps in whole cycles), incr = 4."""
    need(32, 1)
    await reset(dut)
    dut.incr.value = 4
    # cycle 0: first packet. VC was 0, now = 0 -> stamp = 0 + 4.
    assert await cycle(dut, fire=1) == 4
    # cycle 1: back-to-back packet. VC = 4 is ahead of now = 1 -> 4 + 4.
    assert await cycle(dut, fire=1) == 8
    # cycle 2: again -> 12. The tenant is now sending faster than its
    # reservation (one packet per 4 cycles), so VC runs ahead of real time.
    assert await cycle(dut, fire=1) == 12
    # cycles 3..19: idle. The offered stamp follows max(now, VC) + 4.
    for c in range(3, 20):
        assert await cycle(dut) == max(c, 12) + 4
    # cycle 20: VC = 12 is behind now = 20 -> restart from now: 20 + 4.
    # (An idle tenant does not bank credit.)
    assert await cycle(dut, fire=1) == 24
    # Run ahead with 10 back-to-back packets: 28, 32, ..., 64 (cycles 21-30).
    assert [await cycle(dut, fire=1) for _ in range(10)] == list(range(28, 65, 4))
    # cycle 31: clear (frame reset) -> VC <- now (31). Cycle 32's stamp = 32 + 4.
    await cycle(dut, clear=1)
    assert await cycle(dut, fire=1) == 36
    # Changing incr takes effect immediately (weight reprogrammed).
    assert await cycle(dut, fire=1, incr=1) == 37


@cocotb.test()
async def test_random_vs_python(dut):
    """W = 32, NOW_STEP = 4. A slice of a 4-slice tenant (weight 4), C = 8:
    tile.VirtualClockStamper(scope="slice") has scale 4 and increment 32.
    3000 cycles with random injections; every stamp must match exactly."""
    need(32, 4)
    model = VirtualClockStamper({"A": 4}, scope="slice", period=8)
    assert (model.scale, model.increment["A"]) == (NOW_STEP, 32)
    await reset(dut)
    dut.incr.value = model.increment["A"]
    rng = random.Random(4)
    fired = 0
    for c in range(3000):
        fire = int(rng.random() < 0.3)
        got = await cycle(dut, fire=fire)
        if fire:
            expected = model.stamp("A", (0, 0), c)
            assert got == expected & MASK, f"cycle {c}: rtl={got} python={expected}"
            fired += 1
    assert fired > 800


@cocotb.test()
async def test_wraparound(dut):
    """W = 8, NOW_STEP = 1: counters wrap every 256 cycles. With incr = 3 and
    ~25% injection the clock stays within 2^(W-1) of now, so the RTL's
    stamps must equal Python's unbounded stamps modulo 256 for 4000 cycles
    (about 15 wraps)."""
    need(8, 1)
    model = VirtualClockStamper({"A": 1}, scope="slice", period=3)   # increment 3
    await reset(dut)
    dut.incr.value = 3
    rng = random.Random(5)
    for c in range(4000):
        fire = int(rng.random() < 0.25)
        got = await cycle(dut, fire=fire)
        if fire:
            expected = model.stamp("A", (0, 0), c)
            assert expected - c < 1 << (W - 1), "test setup let VC run too far ahead"
            assert got == expected & MASK, f"cycle {c}: rtl={got} python={expected}"
