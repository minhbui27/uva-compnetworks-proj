"""Checks for tile.py. Run: python3 -m unittest -v test_tile"""

import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from collections import Counter
from tile import (Mesh, OldestFirstArbiter, Packet, RoundRobinArbiter, Router,
                  Stats, TrafficEvent,
                  VirtualClockStamper, WVCArbiter, bernoulli_traffic, grid_text,
                  parse_grid, random_allocation)
from experiment import Config, jain, run

CORNER_MAP = {("A", 0): (0, 0), ("A", 1): (3, 3)}


def corner_mesh(**options):
    """4x4 mesh with one packet from (0,0) to (3,3) at cycle 0."""
    return Mesh(4, 4, CORNER_MAP, {(0, 0): [TrafficEvent(0, "A", 0, 1)]}, **options)


def received_at(mesh, coordinate):
    return [(p, a) for p, a in mesh.stats.delivered if p.dst == coordinate]


def run_random_8x8(seed, rate=0.3, stop=200, limit=3000):
    """Bernoulli traffic for `stop` cycles, then run until the mesh drains."""
    rank_map = random_allocation(8, 8, dict.fromkeys("ABCD", 16), seed)
    mesh = Mesh(8, 8, rank_map, bernoulli_traffic(rank_map, rate, seed, stop))
    mesh.run(stop)
    while mesh.in_flight() and mesh.cycle < limit:
        mesh.step()
    return mesh


class TimingAndRouting(unittest.TestCase):
    def test_one_hop_per_cycle(self):
        mesh = corner_mesh()
        mesh.step()
        self.assertEqual(len(mesh.tiles[(1, 0)].router.inputs["W"]), 1)
        self.assertEqual(len(mesh.tiles[(2, 0)].router.inputs["W"]), 0)
        mesh.run(6)
        packet, arrival = received_at(mesh, (3, 3))[0]
        self.assertEqual((packet.inject_cycle, arrival), (0, 7))

    def test_self_delivery(self):
        mesh = Mesh(1, 1, {("A", 0): (0, 0)}, {(0, 0): [TrafficEvent(3, "A", 0, 0)]})
        mesh.run(4)
        self.assertEqual(mesh.stats.delivered[0][1], 4)


class Arbitration(unittest.TestCase):
    def test_round_robin(self):
        router = Router((0, 0))
        for i, port in enumerate(("N", "W", "L")):
            router.inputs[port].append(Packet(i, "A", (0, 0), (1, 0), 0, 0))
        winners = []
        for _ in range(3):
            port = router.arbitrate("E")
            winners.append(port)
            router.take("E", port)
        self.assertEqual(winners, ["N", "W", "L"])

    def test_oldest_first_is_pluggable(self):
        router = Router((0, 0), arbiter=OldestFirstArbiter)
        for pid, (port, injected) in enumerate((("N", 5), ("W", 2), ("L", 9))):
            router.inputs[port].append(Packet(pid, "A", (0, 0), (1, 0), 0, injected))
        winners = []
        for _ in range(3):
            port = router.arbitrate("E")
            winners.append(port)
            router.take("E", port)
        self.assertEqual(winners, ["W", "N", "L"])

    def test_blocked_packet_stays_queued(self):
        router, neighbor = Router((0, 0), 1), Router((1, 0), 1)
        router.neighbors["E"] = neighbor
        packet = Packet(0, "A", (0, 0), (1, 0), 0, 0)
        router.inputs["L"].append(packet)
        neighbor.inputs["W"].append(packet)
        self.assertEqual(router.plan_transfers(), [])
        self.assertEqual(list(router.inputs["L"]), [packet])
        self.assertEqual(router.arbiter.pointer["E"], 0)


class Queues(unittest.TestCase):
    def test_contention_and_finite_queues(self):
        mapping = {("A", 0): (0, 0), ("A", 1): (0, 1), ("A", 2): (3, 3)}
        traffic = {mapping[("A", rank)]: [TrafficEvent(c, "A", rank, 2) for c in range(20)]
                   for rank in (0, 1)}
        mesh = Mesh(4, 4, mapping, traffic, fifo_depth=1)
        for _ in range(120):
            mesh.step()
            for tile in mesh.tiles.values():
                self.assertTrue(all(len(q) <= 1 for q in tile.router.inputs.values()))
        received = received_at(mesh, (3, 3))
        self.assertEqual(len(received), 40)
        self.assertEqual(len({p.pid for p, _ in received}), 40)

    def test_gen_cycle_kept_and_ni_wait_measured(self):
        # Two messages created at cycle 0 on one tile: only one can inject per
        # cycle, so the second waits one cycle in the NI.
        mesh = Mesh(2, 1, {("A", 0): (0, 0), ("A", 1): (1, 0)},
                    {(0, 0): [TrafficEvent(0, "A", 0, 1)] * 2})
        mesh.run(5)
        waits = [p.inject_cycle - p.gen_cycle for p in mesh.stats.injected]
        self.assertEqual(waits, [0, 1])
        self.assertEqual(mesh.summary()["A"]["src_queue_avg"], 0.5)

    def test_full_ni_inbound_blocks_router(self):
        # NI holds one packet and the stub empties it only every 4th cycle,
        # so packets back up in the router instead of being lost.
        mapping = {("A", 0): (0, 0), ("A", 1): (1, 0)}
        mesh = Mesh(2, 1, mapping, {(0, 0): [TrafficEvent(c, "A", 0, 1) for c in range(6)]},
                    ni_depth=1, consume_interval=4)
        ni = mesh.tiles[(1, 0)].network_interface
        backed_up = False
        for _ in range(60):
            mesh.step()
            self.assertLessEqual(len(ni.inbound), 1)
            backed_up |= len(mesh.tiles[(1, 0)].router.inputs["W"]) > 0
        self.assertTrue(backed_up)
        self.assertEqual(len(mesh.stats.delivered), 6)
        # The stub frees the NI on cycles 4, 8, 12...; the next packet lands
        # at the end of that same cycle.
        self.assertEqual([a for _, a in mesh.stats.delivered], [2, 5, 9, 13, 17, 21])


class StatsAndTrace(unittest.TestCase):
    def test_summary_for_one_packet(self):
        mesh = corner_mesh()
        mesh.run(10)
        a = mesh.summary()["A"]
        self.assertEqual(a["slices"], 2)
        self.assertEqual((a["offered"], a["accepted"]), (0.1, 0.1))
        self.assertEqual(a["accepted_per_slice"], 0.05)
        self.assertEqual((a["lat_avg"], a["src_queue_avg"]), (7, 0))
        # A window that ends before delivery counts nothing as accepted.
        self.assertEqual(mesh.summary(0, 5)["A"]["accepted"], 0)

    def test_grant_trace_file(self):
        mesh = corner_mesh()
        mesh.run(10)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "grants.csv"
            mesh.stats.write_grant_trace(path)
            with open(path, newline="") as handle:
                rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 7)               # 6 hops + local delivery
        self.assertEqual(rows[0]["router"], "(0, 0)")
        self.assertEqual(rows[0]["input_port"], "L")
        self.assertEqual(rows[0]["to"], "(1, 0)")
        self.assertEqual(rows[-1]["to"], "NI")
        self.assertEqual([int(r["cycle"]) for r in rows], list(range(7)))


class LargeMesh(unittest.TestCase):
    def test_8x8_random_traffic_drains_without_deadlock(self):
        mesh = run_random_8x8(seed=1)
        self.assertGreater(len(mesh.stats.generated), 1000)
        self.assertEqual(mesh.in_flight(), 0)        # every message delivered
        pids = [p.pid for p, _ in mesh.stats.delivered]
        self.assertEqual(len(pids), len(set(pids)))  # none duplicated
        for tile in mesh.tiles.values():
            self.assertFalse(any(tile.router.inputs.values()))

    def test_same_seed_gives_identical_runs(self):
        first, second = run_random_8x8(seed=7), run_random_8x8(seed=7)
        self.assertEqual(first.stats.grants, second.stats.grants)
        self.assertEqual(first.summary(0, 200), second.summary(0, 200))

    def test_different_seed_changes_run(self):
        self.assertNotEqual(run_random_8x8(seed=7).stats.grants,
                            run_random_8x8(seed=8).stats.grants)


# --------------------------------------------------------------------------
# Spec acceptance tests (phase 1) and the additions made in v3
# --------------------------------------------------------------------------

WARMUP, MEASURE = 200, 3000


def saturated(rank, dst_rank, tenant="A"):
    return [TrafficEvent(c, tenant, rank, dst_rank) for c in range(WARMUP + MEASURE + 10)]


def throughput_by_src(mesh, dst=None):
    got = Counter(p.src for p, a in mesh.stats.delivered
                  if (dst is None or p.dst == dst) and WARMUP <= a - 1 < WARMUP + MEASURE)
    return {src: n / MEASURE for src, n in got.items()}


def accepted_by_tenant(mesh):
    return {t: m["accepted"] for t, m in mesh.summary(WARMUP, WARMUP + MEASURE).items()}


# Three tenants, three flows that merge on the link (2,0) -> (3,0).
PARKING = {("A", 0): (0, 0), ("A", 1): (3, 1), ("B", 0): (1, 0), ("B", 1): (3, 2),
           ("C", 0): (2, 0), ("C", 1): (3, 3)}


def parking_mesh(arbiter, rank_map=PARKING, scope="tenant"):
    slices = Counter(t for t, _ in rank_map)
    stamper = (VirtualClockStamper(slices, scope=scope)
               if arbiter is WVCArbiter else None)
    traffic = bernoulli_traffic(rank_map, 1.0, 1, pattern="rank0_to_last")
    mesh = Mesh(4, 4, rank_map, traffic, arbiter=arbiter, stamper=stamper,
                record_grants=False)
    mesh.run(WARMUP + MEASURE)
    return mesh


class Acceptance(unittest.TestCase):
    def test_xy_route_visits_x_then_y(self):
        mesh = Mesh(4, 3, {("A", 0): (0, 0), ("A", 1): (3, 2)},
                    {(0, 0): [TrafficEvent(0, "A", 0, 1)]})
        mesh.run(10)
        hops = [g.router for g in mesh.stats.grants]
        self.assertEqual(hops, [(0, 0), (1, 0), (2, 0), (3, 0), (3, 1), (3, 2)])

    def test_zero_load_latency_is_hops_plus_one(self):
        for src, dst in (((0, 0), (3, 2)), ((7, 7), (0, 0)), ((2, 5), (2, 1))):
            mesh = Mesh(8, 8, {("A", 0): src, ("A", 1): dst},
                        {src: [TrafficEvent(5, "A", 0, 1)]})
            mesh.run(40)
            packet, arrival = mesh.stats.delivered[0]
            hops = abs(src[0] - dst[0]) + abs(src[1] - dst[1])
            self.assertEqual(arrival - packet.inject_cycle, hops + 1)

    def test_conservation_every_cycle(self):
        rank_map = random_allocation(8, 8, {"A": 32, "B": 32}, seed=3)
        mesh = Mesh(8, 8, rank_map, bernoulli_traffic(rank_map, 0.5, 3))
        for _ in range(600):
            mesh.step()
            in_routers = sum(len(q) for t in mesh.tiles.values()
                             for q in t.router.inputs.values())
            self.assertEqual(len(mesh.stats.injected),
                             len(mesh.stats.delivered) + in_routers)

    def test_one_saturated_flow_gets_the_link(self):
        mesh = Mesh(2, 1, {("A", 0): (0, 0), ("A", 1): (1, 0)}, {(0, 0): saturated(0, 1)})
        mesh.run(WARMUP + MEASURE)
        self.assertAlmostEqual(throughput_by_src(mesh)[(0, 0)], 1.0, delta=0.01)

    def test_two_flows_merging_split_the_link(self):
        rank_map = {("A", 0): (0, 1), ("A", 1): (1, 0), ("A", 2): (1, 2)}
        mesh = Mesh(3, 3, rank_map, {(0, 1): saturated(0, 2), (1, 0): saturated(1, 2)})
        mesh.run(WARMUP + MEASURE)
        for value in throughput_by_src(mesh).values():
            self.assertAlmostEqual(value, 0.5, delta=0.01)

    def test_parking_lot_line(self):
        rank_map = {("A", i): (i, 0) for i in range(4)}
        mesh = Mesh(4, 1, rank_map, {(i, 0): saturated(i, 3) for i in range(3)})
        mesh.run(WARMUP + MEASURE)
        got = throughput_by_src(mesh)
        for src, expected in (((0, 0), 0.25), ((1, 0), 0.25), ((2, 0), 0.5)):
            self.assertAlmostEqual(got[src], expected, delta=0.01)

    def test_result_independent_of_router_visit_order(self):
        def deliveries(reverse):
            rank_map = random_allocation(4, 4, {"A": 8, "B": 8}, seed=5)
            mesh = Mesh(4, 4, rank_map, bernoulli_traffic(rank_map, 0.6, 5), fifo_depth=2)
            if reverse:
                mesh.tiles = dict(reversed(list(mesh.tiles.items())))
            mesh.run(400)
            return sorted((p.src, p.dst, p.gen_cycle, p.inject_cycle, a)
                          for p, a in mesh.stats.delivered)
        self.assertEqual(deliveries(False), deliveries(True))


class WeightedVirtualClock(unittest.TestCase):
    def test_parking_lot_rr_vs_wvc(self):
        rr = accepted_by_tenant(parking_mesh(RoundRobinArbiter))
        self.assertAlmostEqual(rr["C"], 0.5, delta=0.01)
        wvc = accepted_by_tenant(parking_mesh(WVCArbiter))
        for value in wvc.values():
            self.assertAlmostEqual(value, 1 / 3, delta=0.01)

    def test_weight_follows_slices_with_tenant_clock(self):
        rank_map = dict(PARKING)
        rank_map[("B", 1)], rank_map[("B", 2)], rank_map[("B", 3)] = (0, 1), (1, 1), (3, 2)
        wvc = accepted_by_tenant(parking_mesh(WVCArbiter, rank_map))
        self.assertAlmostEqual(wvc["B"], 0.5, delta=0.01)       # weight 4 of 8
        self.assertAlmostEqual(wvc["A"], 0.25, delta=0.01)
        # With one clock per slice only B's one sending slice counts: equal shares.
        per_slice = accepted_by_tenant(parking_mesh(WVCArbiter, rank_map, "slice"))
        self.assertAlmostEqual(per_slice["B"], 1 / 3, delta=0.01)

    def test_stamper_formula(self):
        stamper = VirtualClockStamper({"A": 2, "B": 4}, period=8)
        self.assertEqual(stamper.scale, 4)                        # lcm(2, 4)
        # A: increment = 8 cycles / 2 = 4 cycles = 16 units of 1/4 cycle.
        self.assertEqual(stamper.stamp("A", (0, 0), 0), 16)
        self.assertEqual(stamper.stamp("A", (1, 0), 0), 32)       # shared tenant clock
        self.assertEqual(stamper.stamp("A", (0, 0), 100), 400 + 16)  # max(now, VC)
        self.assertEqual(stamper.stamp("B", (0, 0), 0), 8)

    def test_stamps_reach_packets(self):
        rank_map = {("A", 0): (0, 0), ("A", 1): (1, 0)}
        mesh = Mesh(2, 1, rank_map, {(0, 0): [TrafficEvent(0, "A", 0, 1)] * 3},
                    arbiter=WVCArbiter,
                    stamper=VirtualClockStamper({"A": 2}, period=4))
        mesh.run(10)
        # scale = lcm(2) = 2 units per cycle; increment = 4 cycles / 2 = 2 cycles = 4 units
        self.assertEqual([p.stamp for p in mesh.stats.injected], [4, 8, 12])

    def test_wvc_choose_smallest_stamp(self):
        router = Router((0, 0), arbiter=WVCArbiter)
        for pid, (port, stamp) in enumerate((("N", 30), ("W", 10), ("L", 20))):
            router.inputs[port].append(Packet(pid, "A", (0, 0), (1, 0), 0, 0, stamp))
        self.assertEqual(router.arbitrate("E"), "W")


class TrafficAndAllocation(unittest.TestCase):
    def test_patterns(self):
        rank_map = {("A", r): (r, 0) for r in range(4)}
        ring = bernoulli_traffic(rank_map, 1.0, 0, pattern="ring")
        self.assertEqual([ring[(r, 0)].dst_ranks for r in range(4)],
                         [(1,), (2,), (3,), (0,)])
        last = bernoulli_traffic(rank_map, 1.0, 0, pattern="rank0_to_last")
        self.assertEqual(list(last), [(0, 0)])
        self.assertEqual(last[(0, 0)].dst_ranks, (3,))

    def test_per_tenant_rate(self):
        rank_map = {("A", 0): (0, 0), ("A", 1): (1, 0), ("B", 0): (0, 1), ("B", 1): (1, 1)}
        traffic = bernoulli_traffic(rank_map, {"A": 1.0, "B": 0.0}, 0)
        self.assertEqual(traffic[(0, 0)].rate, 1.0)
        self.assertEqual(traffic[(0, 1)].rate, 0.0)

    def test_same_slice_same_traffic_on_any_tile(self):
        first = bernoulli_traffic({("A", 0): (0, 0), ("A", 1): (1, 0)}, 0.5, 9)
        moved = bernoulli_traffic({("A", 0): (5, 5), ("A", 1): (1, 0)}, 0.5, 9)
        a = [first[(0, 0)].generate(c) for c in range(50)]
        b = [moved[(5, 5)].generate(c) for c in range(50)]
        self.assertEqual(a, b)

    def test_grid_parse_and_print(self):
        rank_map, width, height = parse_grid("// comment\nA0 . B0 #\n. A1 B1 .\n")
        self.assertEqual((width, height), (4, 2))
        self.assertEqual(rank_map, {("A", 0): (0, 0), ("B", 0): (2, 0),
                                    ("A", 1): (1, 1), ("B", 1): (2, 1)})
        self.assertEqual(parse_grid(grid_text(rank_map, 4, 2))[0], rank_map)
        with self.assertRaises(ValueError):
            parse_grid("A0 A0")
        with self.assertRaises(ValueError):
            parse_grid("A0 A2")


class MetricsAndOutputs(unittest.TestCase):
    def test_p99_and_link_utilization(self):
        mesh = corner_mesh()
        mesh.stats.link_window = (0, 10)
        mesh.run(10)
        a = mesh.summary()["A"]
        self.assertEqual((a["lat_p99"], a["lat_total_avg"]), (7, 7))
        util = mesh.stats.link_utilization()
        self.assertEqual(util[((0, 0), "E")], 0.1)
        self.assertEqual(util[((3, 3), "L")], 0.1)

    def test_rtl_trace_format(self):
        mesh = corner_mesh()
        mesh.run(10)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trace.csv"
            mesh.stats.write_rtl_trace(path)
            lines = path.read_text().splitlines()
        self.assertEqual(lines[0], "cycle,router_x,router_y,out_port,in_port,pid,tenant")
        self.assertEqual(lines[1], "0,0,0,E,L,0,A")
        self.assertEqual(lines[-1], "6,3,3,L,N,0,A")
        self.assertEqual(len(lines), 8)

    def test_jain(self):
        self.assertEqual(jain([1, 1, 1, 1]), 1.0)
        self.assertEqual(jain([1, 0, 0, 0]), 0.25)

    def test_config_run_is_deterministic(self):
        config = Config(width=4, height=4, tenants={"A": 4, "B": 12}, rate=0.6,
                        policy="wvc", warmup=100, measure=500)
        self.assertEqual(run(config).rows, run(config).rows)


if __name__ == "__main__":
    unittest.main()
