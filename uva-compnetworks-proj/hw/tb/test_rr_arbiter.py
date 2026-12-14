"""cocotb tests for rtl/rr_arbiter.sv (N = 5, inputs ordered N, E, S, W, L).

Timing used by every test: inputs change just after a falling edge, the
combinational grant is checked 1 ns later (decide phase), and the pointer
updates at the next rising edge (commit phase).
"""

import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, Timer

from tile import PORTS, RoundRobinArbiter

IDX = {p: i for i, p in enumerate(PORTS)}       # "N" -> 0 ... "L" -> 4


def bits(*ports):
    return sum(1 << IDX[p] for p in ports)


async def reset(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.rst.value, dut.req.value, dut.ready.value = 1, 0, 0
    await ClockCycles(dut.clk, 2)
    dut.rst.value = 0
    await FallingEdge(dut.clk)


async def step(dut, req, ready=1):
    """Drive one cycle; return the granted port name (or None), then commit."""
    dut.req.value, dut.ready.value = req, ready
    await Timer(1, unit="ns")
    gnt = int(dut.gnt.value)
    await FallingEdge(dut.clk)                   # rising edge in between = commit
    assert gnt & (gnt - 1) == 0, f"grant not one-hot: {gnt:05b}"
    return PORTS[gnt.bit_length() - 1] if gnt else None


@cocotb.test()
async def test_directed(dut):
    await reset(dut)

    # 1. Same case as tile.py's test_round_robin: N, W and L all want this
    #    output and each has one packet. Pointer starts at N.
    assert await step(dut, bits("N", "W", "L")) == "N"     # pointer -> E
    assert await step(dut, bits("W", "L")) == "W"          # pointer -> L
    assert await step(dut, bits("L")) == "L"               # pointer -> N (wraps)

    # 2. W and L both always requesting: they alternate.
    got = [await step(dut, bits("W", "L")) for _ in range(4)]
    assert got == ["W", "L", "W", "L"], got

    # 3. Downstream full (ready = 0): nothing granted, pointer must not move.
    assert await step(dut, bits("W", "L"), ready=0) is None
    assert await step(dut, bits("W", "L"), ready=0) is None
    assert await step(dut, bits("W", "L")) == "W"          # W's turn, as before

    # 4. Nobody requesting: no grant, pointer unchanged (L is next).
    assert await step(dut, 0) is None
    assert await step(dut, bits("N", "L")) == "L"

    # 5. Synchronous reset puts the pointer back at N.
    dut.rst.value = 1
    await FallingEdge(dut.clk)
    dut.rst.value = 0
    assert await step(dut, bits("E", "S", "W", "L", "N")) == "N"


@cocotb.test()
async def test_random_vs_python(dut):
    """5000 random cycles against tile.RoundRobinArbiter."""
    await reset(dut)
    model = RoundRobinArbiter()
    rng = random.Random(1)
    for cycle in range(5000):
        req = rng.randrange(32)
        ready = int(rng.random() < 0.8)
        requests = {p: None for p in PORTS if req >> IDX[p] & 1}
        expected = model.choose("E", requests) if (requests and ready) else None
        got = await step(dut, req, ready)
        assert got == expected, f"cycle {cycle}: req={req:05b} ready={ready} " \
                                f"rtl={got} python={expected}"
        if expected is not None:
            model.granted("E", expected)
