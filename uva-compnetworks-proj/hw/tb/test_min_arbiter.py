"""cocotb tests for rtl/min_arbiter.sv (5 inputs N, E, S, W, L; W-bit keys).

The module is combinational, so each test just drives inputs, waits 1 ns
and reads the grant. The key width comes from the W environment variable
(set by run_tests.py to match the build).
"""

import os
import random

import cocotb
from cocotb.triggers import Timer

from tile import PORTS, OldestFirstArbiter, Packet, WVCArbiter

W = int(os.environ.get("W", "16"))
MASK = (1 << W) - 1


def earlier(a, b):
    """Reference for the RTL comparison: a strictly before b, modulo 2^W."""
    return ((a - b) & MASK) >> (W - 1) == 1


def reference(req, keys):
    """Smallest key among requesters (modular), ties to the lowest index."""
    best = None
    for i in range(5):
        if req >> i & 1 and (best is None or earlier(keys[i], keys[best])):
            best = i
    return best


async def drive(dut, req, keys, ready=1):
    dut.req.value = req
    dut.key.value = sum((k & MASK) << (i * W) for i, k in enumerate(keys))
    dut.ready.value = ready
    await Timer(1, unit="ns")
    gnt = int(dut.gnt.value)
    assert gnt & (gnt - 1) == 0, f"grant not one-hot: {gnt:05b}"
    return gnt.bit_length() - 1 if gnt else None


@cocotb.test()
async def test_directed(dut):
    N, E, S, Wp, L = range(5)
    # 1. A single requester always wins, whatever its key.
    assert await drive(dut, 1 << S, [0, 0, 999, 0, 0]) == S
    # 2. Same case as tile.py's test_oldest_first_is_pluggable:
    #    N has key 5, W has 2, L has 9 -> W (smallest).
    assert await drive(dut, 0b11001, [5, 0, 0, 2, 9]) == Wp
    # 3. Non-requesters are ignored even with a smaller key.
    assert await drive(dut, 0b10001, [5, 0, 0, 2, 9]) == N
    # 4. Tie: E and S both have key 7 -> lower index (E).
    assert await drive(dut, 0b00110, [0, 7, 7, 0, 0]) == E
    # 5. Wrap-around: N's key is just below 2^W, E's key just wrapped past 0.
    #    N is earlier (E's counter overflowed); plain unsigned min would say E.
    assert await drive(dut, 0b00011, [MASK - 15, 16, 0, 0, 0]) == N
    # 6. Downstream not ready -> no grant.
    assert await drive(dut, 0b11111, [1, 2, 3, 4, 5], ready=0) is None
    # 7. No requests -> no grant.
    assert await drive(dut, 0, [1, 2, 3, 4, 5]) is None
    # 8. Input 4 (L) can win against all others.
    assert await drive(dut, 0b11111, [50, 40, 30, 20, 10]) == L


@cocotb.test()
async def test_random_vs_reference(dut):
    """20000 vectors with keys clustered near a random base (including bases
    near 2^W) so ties and wrap-around both happen often."""
    rng = random.Random(2)
    for n in range(20000):
        base = rng.randrange(1 << W)
        spread = rng.choice([4, 64, 1 << (W - 2)])
        keys = [(base + rng.randrange(spread)) & MASK for _ in range(5)]
        req = rng.randrange(32)
        ready = int(rng.random() < 0.9)
        expected = reference(req, keys) if ready else None
        got = await drive(dut, req, keys, ready)
        assert got == expected, f"vector {n}: req={req:05b} keys={keys} " \
                                f"rtl={got} ref={expected}"


@cocotb.test()
async def test_random_vs_python_policies(dut):
    """Distinct, non-wrapping keys: the RTL must agree with tile.py's
    WVCArbiter (key = stamp) and OldestFirstArbiter (key = inject_cycle)."""
    rng = random.Random(3)
    wvc, oldest = WVCArbiter(), OldestFirstArbiter()
    for n in range(5000):
        keys = rng.sample(range(1 << (W - 1)), 5)          # distinct, no wrap
        req = rng.randrange(1, 32)
        got = await drive(dut, req, keys)
        heads = {p: Packet(pid=i, tenant="A", src=(0, 0), dst=(1, 0), gen_cycle=0,
                           inject_cycle=keys[i], stamp=keys[i])
                 for i, p in enumerate(PORTS) if req >> i & 1}
        assert PORTS[got] == wvc.choose("E", heads), f"vector {n}: WVC mismatch"
        assert PORTS[got] == oldest.choose("E", heads), f"vector {n}: oldest mismatch"
