"""Cycle-level model of a multi-tenant on-chip mesh network.

Each tile (one per mesh coordinate) holds:
  * a traffic generator - the compute stub that decides when messages are made,
  * a network interface (NI) - turns (tenant, rank) into (x, y), queues and
    injects packets, and receives packets addressed to this tile,
  * a router - five input FIFOs (N, E, S, W, L), XY routing, and an arbiter
    per output port that picks which waiting packet goes next,
  * a clock.

Conventions: east increases x, south increases y. XY routing moves along x
first, then y. Mesh.step() plans every router's moves from the same network
state and then commits them together, so a packet crosses at most one link
per cycle. Run this file for a one-packet demo.
"""

import csv
import math
import random
import re
from collections import Counter, deque
from dataclasses import astuple, dataclass, fields
from itertools import count


PORTS = ("N", "E", "S", "W", "L")          # L = local port to/from the NI
OFFSETS = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}
OPPOSITE = {"N": "S", "E": "W", "S": "N", "W": "E"}


# --------------------------------------------------------------------------
# Data records
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class TrafficEvent:
    """A message request: on gen_cycle, slice src_rank of a tenant sends to
    slice dst_rank of the same tenant. Ranks are logical, not coordinates."""

    gen_cycle: int
    tenant: str
    src_rank: int
    dst_rank: int


@dataclass(frozen=True)
class Packet:
    """A message travelling through the mesh.

    gen_cycle    - cycle the traffic generator created the message
    inject_cycle - cycle the router accepted it from the NI
    so inject_cycle - gen_cycle is the time it waited in the NI queue.
    stamp        - virtual-clock deadline written by the NI (0 when no
                   stamper is used); WVCArbiter grants the smallest stamp.
    """

    pid: int
    tenant: str
    src: tuple[int, int]
    dst: tuple[int, int]
    gen_cycle: int
    inject_cycle: int
    stamp: int = 0


@dataclass(frozen=True)
class Grant:
    """One arbiter grant (one call to Router.take), for the grant trace."""

    cycle: int
    order: int              # position among all grants in this cycle
    router: tuple[int, int]
    input_port: str
    output_port: str
    to: str                 # next router's (x, y), or "NI" for local delivery
    pid: int
    tenant: str


# --------------------------------------------------------------------------
# Traffic generators (compute stubs). Both offer generate(cycle) -> events.
# --------------------------------------------------------------------------

class TrafficGenerator:
    """Releases a fixed, read-only list of TrafficEvents at their gen_cycle.
    Useful for hand-written tests where the exact timing must be known."""

    def __init__(self, schedule=()):
        events = tuple(sorted(schedule, key=lambda event: event.gen_cycle))
        if any(event.gen_cycle < 0 for event in events):
            raise ValueError("Generation cycles must be nonnegative")
        self.schedule = events
        self._pending = deque(events)

    def generate(self, cycle):
        """Return every not-yet-released event due by this cycle (stable order)."""
        events = []
        while self._pending and self._pending[0].gen_cycle <= cycle:
            events.append(self._pending.popleft())
        return events


class BernoulliTraffic:
    """Random traffic: each cycle, with probability `rate`, create one message
    to a destination rank picked uniformly from `dst_ranks`.

    The random generator is seeded, so the same seed always produces the same
    traffic. Generation stops at stop_cycle (exclusive) if one is given.
    """

    def __init__(self, tenant, src_rank, dst_ranks, rate, seed, stop_cycle=None):
        if not 0.0 <= rate <= 1.0:
            raise ValueError("Rate must be between 0 and 1")
        if not dst_ranks:
            raise ValueError("At least one destination rank is required")
        self.tenant = tenant
        self.src_rank = src_rank
        self.dst_ranks = tuple(dst_ranks)
        self.rate = rate
        self.stop_cycle = stop_cycle
        self._rng = random.Random(seed)

    # called by Tile.prepare_cycle once per cycle. Decides depending on the random seed
    # whether packet will be passed this cycle and if the seed satisfies random > self.rate 
    # then queue the packet. Each even then goes to NetworkInterface.enqueue
    def generate(self, cycle):
        if self.stop_cycle is not None and cycle >= self.stop_cycle:
            return []
        if self._rng.random() >= self.rate:
            return []
        return [TrafficEvent(cycle, self.tenant, self.src_rank,
                             self._rng.choice(self.dst_ranks))]


# These patterns are used for the bernoulli traffic helper class.
# The uniform pattern models "no preferred partner" between slices.
# ring models "always the same partner" A0 -> A1 -> A2 -> ...
# rank0_to_last "only slice 0 send to highest index slice"
PATTERNS = ("uniform", "ring", "rank0_to_last")


# Helper class called by external test setup to create generator objects to be
# passed into Mesh setup. It takes a rank_map and create generator objects
# passing packets between slices within the same Vcore using ranks. Then the
# packet is passed to the NI which then performs physical coords translation and
# then routes.
def bernoulli_traffic(rank_map, rate, seed, stop_cycle=None, pattern="uniform"):
    """Build one BernoulliTraffic per sending slice, keyed by coordinate.

    rate: one probability for every tenant, or {tenant: probability}.
    pattern (destinations stay inside the tenant):
      uniform       - a random other slice of the same tenant
      ring          - rank i sends to rank (i + 1) mod k
      rank0_to_last - only rank 0 sends, always to rank k - 1
    Every slice gets its own seed derived from (seed, tenant, rank), so the
    same slice makes the same messages whatever tile it is placed on.
    """
    if pattern not in PATTERNS:
        raise ValueError(f"Unknown pattern {pattern!r}; use one of {PATTERNS}")
    ranks = {}
    for tenant, rank in rank_map:
        ranks.setdefault(tenant, []).append(rank)
    if len(set(rank_map.values())) != len(rank_map):
        raise ValueError("bernoulli_traffic needs one slice per tile")
    traffic = {}
    for (tenant, rank), coordinate in rank_map.items():
        k = len(ranks[tenant])
        if pattern == "uniform":
            dst_ranks = [r for r in ranks[tenant] if r != rank] or [rank]
        elif pattern == "ring":
            dst_ranks = [(rank + 1) % k]
        else:  # rank0_to_last
            if rank != 0:
                continue
            dst_ranks = [k - 1]
        tenant_rate = rate[tenant] if isinstance(rate, dict) else rate
        traffic[coordinate] = BernoulliTraffic(
            tenant, rank, sorted(dst_ranks), tenant_rate,
            seed=f"{seed}:{tenant}:{rank}", stop_cycle=stop_cycle)
    return traffic


# This function is used to scatter the tiles across the mesh, with the constraint of having at most
# one slice per tile.
def random_allocation(width, height, tenant_sizes, seed):
    """Scatter tenants' slices over random tiles (a fragmented allocation).

    tenant_sizes: {tenant: number_of_slices}. Returns a rank_map
    {(tenant, rank): (x, y)} with at most one slice per tile.
    """
    spots = [(x, y) for y in range(height) for x in range(width)]
    if sum(tenant_sizes.values()) > len(spots):
        raise ValueError("More slices than tiles")
    random.Random(seed).shuffle(spots)
    rank_map = {}
    for tenant, size in tenant_sizes.items():
        for rank in range(size):
            rank_map[(tenant, rank)] = spots[len(rank_map)]
    return rank_map


_GRID_TOKEN = re.compile(r"([A-Za-z]+)(\d+)$")


def parse_grid(text):
    """Read an allocation grid such as

        A0 .  B0 #
        .  A1 B1 .

    Row r is y = r, column c is x = c. "A0" = tenant A, rank 0; "." = free
    tile; "#" = tile used by a tenant that sends no traffic. Lines starting
    with "//" or "%" and blank lines are ignored.
    Returns (rank_map, width, height).
    """
    rows = [line.split() for line in text.splitlines()
            if line.strip() and not line.lstrip().startswith(("//", "%"))]
    if not rows:
        raise ValueError("Empty allocation grid")
    width, height = len(rows[0]), len(rows)
    rank_map = {}
    for y, row in enumerate(rows):
        if len(row) != width:
            raise ValueError(f"Grid row {y} has {len(row)} entries, expected {width}")
        for x, token in enumerate(row):
            if token in (".", "#"):
                continue
            match = _GRID_TOKEN.match(token)
            if not match:
                raise ValueError(f"Bad grid entry {token!r} at ({x}, {y})")
            key = (match.group(1), int(match.group(2)))
            if key in rank_map:
                raise ValueError(f"{token} appears twice in the grid")
            rank_map[key] = (x, y)
    for tenant in {t for t, _ in rank_map}:
        found = sorted(r for t, r in rank_map if t == tenant)
        if found != list(range(len(found))):
            raise ValueError(f"Tenant {tenant} ranks must be 0..k-1, got {found}")
    return rank_map, width, height


def load_grid(path):
    with open(path) as handle:
        return parse_grid(handle.read())


def grid_text(rank_map, width, height):
    """Inverse of parse_grid (free tiles shown as '.'), for printing."""
    cells = [["." for _ in range(width)] for _ in range(height)]
    for (tenant, rank), (x, y) in rank_map.items():
        cells[y][x] = f"{tenant}{rank}"
    size = max(len(c) for row in cells for c in row)
    return "\n".join(" ".join(c.ljust(size) for c in row).rstrip() for row in cells)


# --------------------------------------------------------------------------
# Arbiters. The router hands an arbiter the head packets that want one output
# port; the arbiter returns the winning input port. Swap policies by passing
# a different class to Router/Tile/Mesh (arbiter=...).
# --------------------------------------------------------------------------

class Arbiter:
    """Common interface for all arbitration policies."""

    def choose(self, output, requests):
        """requests: {input_port: head_packet}, never empty. Return a port."""
        raise NotImplementedError

    def granted(self, output, input_port):
        """Called after a grant actually happens (lets a policy update state)."""


class RoundRobinArbiter(Arbiter):
    """Baseline: one rotating pointer per output port, over inputs N,E,S,W,L.
    The pointer moves just past the winner, and only on a real grant."""

    def __init__(self):
        self.pointer = {port: 0 for port in PORTS}

    def choose(self, output, requests):
        start = self.pointer[output]
        for offset in range(len(PORTS)):
            port = PORTS[(start + offset) % len(PORTS)]
            if port in requests:
                return port
        raise ValueError("choose() needs at least one request")

    def granted(self, output, input_port):
        self.pointer[output] = (PORTS.index(input_port) + 1) % len(PORTS)


class OldestFirstArbiter(Arbiter):
    """Age-based baseline: earliest inject_cycle wins; ties go to lower pid."""

    def choose(self, output, requests):
        return min(requests, key=lambda port: (requests[port].inject_cycle,
                                               requests[port].pid))


class WVCArbiter(Arbiter):
    """Weighted virtual clock: smallest NI stamp wins; ties go to the older
    packet, then lower pid. Stateless, so routers need no per-tenant state.
    Only meaningful when the NIs use a VirtualClockStamper."""

    def choose(self, output, requests):
        return min(requests, key=lambda port: (requests[port].stamp,
                                               requests[port].inject_cycle,
                                               requests[port].pid))


ARBITERS = {"rr": RoundRobinArbiter, "oldest": OldestFirstArbiter,
            "wvc": WVCArbiter}


class VirtualClockStamper:
    """Writes WVC stamps at the network interface.

    For every injected packet of tenant j:  VC <- max(now, VC) + C / w_j.

    period (C, in cycles): a tenant with weight w is "reserved" one packet
        every C / w cycles. Once a tenant sends faster than that, its clock
        runs ahead of real time and it loses to tenants that are behind.
    weights: {tenant: w_j}; default w_j = k_j (number of slices).
    scope:
        "tenant" - one clock per tenant shared by all its NIs (the spec's
                   formula; idealised: real hardware would need the NIs of
                   a tenant to share the counter).
        "slice"  - one clock per NI; each slice gets weight w_j / k_j, so a
                   tenant's slices together still have weight w_j.
    Stamps are integers in units of 1/S cycle with S = lcm(weights), so
    every increment is exact (no floating point; RTL-friendly).
    """

    SCOPES = ("tenant", "slice")

    def __init__(self, slices, weights=None, scope="tenant", period=8):
        if scope not in self.SCOPES:
            raise ValueError(f"scope must be one of {self.SCOPES}")
        if not isinstance(period, int) or period < 1:
            raise ValueError("period must be a positive integer")
        self.slices = dict(slices)
        self.weights = dict(slices if weights is None else weights)
        if any(not isinstance(w, int) or w < 1 for w in self.weights.values()):
            raise ValueError("weights must be positive integers")
        self.scope = scope
        self.period = period
        self.scale = math.lcm(*self.weights.values())
        if scope == "tenant":
            self.increment = {t: period * self.scale // w
                              for t, w in self.weights.items()}
        else:
            self.increment = {t: period * self.slices[t] * self.scale // w
                              for t, w in self.weights.items()}
        self.clock = {}

    def stamp(self, tenant, coordinate, cycle):
        key = tenant if self.scope == "tenant" else (tenant, coordinate)
        now = cycle * self.scale
        self.clock[key] = max(now, self.clock.get(key, 0)) + self.increment[tenant]
        return self.clock[key]


# --------------------------------------------------------------------------
# Tile components
# --------------------------------------------------------------------------

class NetworkInterface:
    """Connects a tile's compute stub to its router.

    Outgoing: events wait in an (unbounded) injection queue; at most one
    packet per cycle enters the router's L FIFO, getting its pid then.
    Incoming: packets for this tile land in a bounded inbound FIFO. The
    compute stub removes one packet every `consume_interval` cycles; while
    the FIFO is full, the router must hold packets for this tile.
    """

    def __init__(self, coordinate, rank_map, stats, depth=4, consume_interval=1,
                 stamper=None):
        if not isinstance(depth, int) or depth < 1:
            raise ValueError("NI depth must be a positive integer")
        if not isinstance(consume_interval, int) or consume_interval < 1:
            raise ValueError("consume_interval must be a positive integer")
        self.coordinate = coordinate
        self.rank_map = dict(rank_map)          # (tenant, rank) -> (x, y)
        self.stats = stats
        self.depth = depth
        self.consume_interval = consume_interval
        self.stamper = stamper                  # writes Packet.stamp (WVC)
        self.injection_queue = deque()          # (tenant, src, dst, gen_cycle)
        self.inbound = deque()                  # packets awaiting the stub

    def enqueue(self, event):
        """Translate ranks to coordinates and queue the message for injection."""
        src = self.rank_map[(event.tenant, event.src_rank)]
        dst = self.rank_map[(event.tenant, event.dst_rank)]
        if src != self.coordinate:
            raise ValueError("Traffic event's source rank belongs to another tile")
        self.injection_queue.append((event.tenant, src, dst, event.gen_cycle))
        self.stats.generated.append(event)

    def inject(self, router, cycle, packet_ids):
        """Move at most one queued message into the router's L FIFO."""
        if self.injection_queue and router.has_space("L"):
            tenant, src, dst, gen_cycle = self.injection_queue.popleft()
            stamp = (self.stamper.stamp(tenant, self.coordinate, cycle)
                     if self.stamper is not None else 0)
            packet = Packet(next(packet_ids), tenant, src, dst, gen_cycle, cycle,
                            stamp)
            router.inputs["L"].append(packet)
            self.stats.injected.append(packet)

    def consume(self, cycle):
        """The compute stub takes one inbound packet on every Nth cycle."""
        if self.inbound and cycle % self.consume_interval == 0:
            self.inbound.popleft()

    def has_space(self):
        return len(self.inbound) < self.depth

    def receive(self, packet, arrival_cycle):
        """Accept a packet from the router (space was checked when planning)."""
        self.inbound.append(packet)
        self.stats.delivered.append((packet, arrival_cycle))


class Router:
    """Five input FIFOs, XY routing, and one arbiter object per router that
    decides each output port separately."""

    def __init__(self, coordinate, fifo_depth=4, arbiter=RoundRobinArbiter):
        if not isinstance(fifo_depth, int) or fifo_depth < 1:
            raise ValueError("FIFO depth must be a positive integer")
        self.coordinate = coordinate
        self.fifo_depth = fifo_depth
        self.inputs = {port: deque() for port in PORTS}
        self.arbiter = arbiter()
        self.neighbors = {}        # direction -> neighbouring Router
        self.local = None          # this tile's NetworkInterface

    def has_space(self, port):
        return len(self.inputs[port]) < self.fifo_depth

    def route(self, packet):
        """XY routing: fix x first, then y; 'L' once at the destination."""
        x, y = self.coordinate
        dx, dy = packet.dst
        if dx != x:
            return "E" if dx > x else "W"
        if dy != y:
            return "S" if dy > y else "N"
        return "L"

    def output_ready(self, output):
        """Can the receiver behind this output accept a packet this cycle?"""
        if output == "L":
            return self.local is not None and self.local.has_space()
        neighbor = self.neighbors.get(output)
        return neighbor is not None and neighbor.has_space(OPPOSITE[output])

    def arbitrate(self, output):
        """Return the input port whose head packet wins `output`, or None.
        Only the head (oldest) packet of each FIFO may request."""
        requests = {port: queue[0] for port, queue in self.inputs.items()
                    if queue and self.route(queue[0]) == output}
        return self.arbiter.choose(output, requests) if requests else None

    def plan_transfers(self):
        """Pick at most one winner per ready output, without changing state.
        Returns a list of (output, input_port) grants."""
        grants = []
        for output in PORTS:
            if self.output_ready(output):
                winner = self.arbitrate(output)
                if winner is not None:
                    grants.append((output, winner))
        return grants

    def take(self, output, input_port):
        """Carry out one grant: pop the packet and tell the arbiter."""
        packet = self.inputs[input_port].popleft()
        self.arbiter.granted(output, input_port)
        return packet


class Tile:
    """One mesh node: traffic generator, network interface, router, clock.

    `traffic` is either a list of TrafficEvents or any object with a
    generate(cycle) method (such as BernoulliTraffic).
    """

    def __init__(self, x, y, rank_map, traffic=(), fifo_depth=4,
                 arbiter=RoundRobinArbiter, ni_depth=4, consume_interval=1,
                 stats=None, stamper=None):
        self.coordinate = (x, y)
        self.clock = 0
        # if a traffic generator is chosen such as Bernoulli then that gets used, otherwise
        # we use the standard traffic generator with hand-written packets.
        self.traffic_generator = (traffic if hasattr(traffic, "generate")
                                  else TrafficGenerator(traffic))
        stats = Stats(rank_map) if stats is None else stats
        self.network_interface = NetworkInterface(
            self.coordinate, rank_map, stats, ni_depth, consume_interval,
            stamper)
        self.router = Router(self.coordinate, fifo_depth, arbiter)
        self.router.local = self.network_interface

    def prepare_cycle(self, cycle, packet_ids):
        """Start of a cycle: stub consumes/creates messages, NI injects one."""
        self.clock = cycle
        self.network_interface.consume(cycle)
        for event in self.traffic_generator.generate(cycle):
            self.network_interface.enqueue(event)
        self.network_interface.inject(self.router, cycle, packet_ids)


# --------------------------------------------------------------------------
# Statistics
# --------------------------------------------------------------------------

class Stats:
    """Raw records of everything that happened, plus per-tenant summaries.

    generated   - TrafficEvents created by the stubs
    injected    - Packets accepted by routers
    delivered   - (packet, arrival_cycle) placed in the destination NI
    grants      - Grant records, in the order they happened (only if
                  record_grants; turn it off for long runs to save memory)
    link_counts - {(router_xy, output_port): packets sent}, counted only
                  inside link_window (start, end) when one is set
    """

    def __init__(self, rank_map, record_grants=True):
        self.slices = Counter(tenant for tenant, _ in rank_map)
        self.record_grants = record_grants
        self.generated = []
        self.injected = []
        self.delivered = []
        self.grants = []
        self.link_counts = Counter()
        self.link_window = None

    def count_link(self, cycle, router, output):
        window = self.link_window
        if window is None or window[0] <= cycle < window[1]:
            self.link_counts[(router, output)] += 1

    def link_utilization(self, cycles=None):
        """{(router_xy, output_port): packets per cycle}. Uses the length of
        link_window unless `cycles` is given."""
        if cycles is None:
            if self.link_window is None:
                raise ValueError("Give cycles= when no link_window is set")
            cycles = self.link_window[1] - self.link_window[0]
        return {key: n / cycles for key, n in sorted(self.link_counts.items())}

    def summary(self, start, end):
        """Per-tenant metrics for the measure window of cycles start..end-1.

        A delivery recorded with arrival_cycle a happened during cycle a-1.
        offered / accepted are packets per cycle (whole tenant);
        accepted_per_slice = accepted / slices;
        lat_avg / lat_p99 are network time (arrival - inject) of packets
        delivered in the window; lat_total_avg adds the NI wait
        (arrival - gen); src_queue_avg is NI wait (inject - gen), counted
        over packets injected in the window.
        """
        if end <= start:
            raise ValueError("Measure window must contain at least one cycle")
        window = end - start

        def inside(cycle):
            return start <= cycle < end

        result = {}
        for tenant, slices in sorted(self.slices.items()):
            generated = sum(1 for e in self.generated
                            if e.tenant == tenant and inside(e.gen_cycle))
            injected = [p for p in self.injected
                        if p.tenant == tenant and inside(p.inject_cycle)]
            delivered = [(p, a) for p, a in self.delivered
                         if p.tenant == tenant and inside(a - 1)]
            latencies = [a - p.inject_cycle for p, a in delivered]
            accepted = len(delivered) / window
            result[tenant] = {
                "slices": slices,
                "offered": generated / window,
                "accepted": accepted,
                "accepted_per_slice": accepted / slices,
                "lat_avg": _mean(latencies),
                "lat_p99": _percentile(latencies, 99),
                "lat_total_avg": _mean(a - p.gen_cycle for p, a in delivered),
                "src_queue_avg": _mean(p.inject_cycle - p.gen_cycle
                                       for p in injected),
            }
        return result

    def write_grant_trace(self, path):
        """Save every grant to a CSV file, one row per grant (verbose format
        with the grant order and the receiving router; for debugging)."""
        with open(path, "w", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow([field.name for field in fields(Grant)])
            writer.writerows(astuple(grant) for grant in self.grants)

    RTL_TRACE_HEADER = "cycle,router_x,router_y,out_port,in_port,pid,tenant"

    def write_rtl_trace(self, path):
        """Save the grant trace in the format replayed against the RTL:

            cycle,router_x,router_y,out_port,in_port,pid,tenant

        One header line, then one line per grant in the order grants were
        made (cycle, then routers in (y, x) order, then output N,E,S,W,L).
        Integers and port letters only, no spaces, '\\n' line endings.
        """
        if not self.record_grants:
            raise ValueError("Grants were not recorded (record_grants=False)")
        with open(path, "w", newline="\n") as handle:
            handle.write(self.RTL_TRACE_HEADER + "\n")
            for g in self.grants:
                handle.write(f"{g.cycle},{g.router[0]},{g.router[1]},"
                             f"{g.output_port},{g.input_port},{g.pid},{g.tenant}\n")


def _mean(values):
    values = list(values)
    return sum(values) / len(values) if values else None


def _percentile(values, pct):
    """Nearest-rank percentile (an actual sample value); None if empty."""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(pct / 100 * len(ordered)) - 1)]


# --------------------------------------------------------------------------
# Mesh
# --------------------------------------------------------------------------

class Mesh:
    """A width x height grid of tiles that advance on one shared clock.

    traffic: {(x, y): list of TrafficEvents or a generator object}.
    arbiter: arbiter class used by every router (RoundRobinArbiter default).
    """

    def __init__(self, width, height, rank_map, traffic=None, fifo_depth=4,
                 arbiter=RoundRobinArbiter, ni_depth=4, consume_interval=1,
                 stamper=None, record_grants=True):
        if width < 1 or height < 1:
            raise ValueError("Mesh dimensions must be positive")
        coordinates = {(x, y) for y in range(height) for x in range(width)}
        if any(location not in coordinates for location in rank_map.values()):
            raise ValueError("Rank mapping points outside the mesh")
        traffic = {} if traffic is None else traffic
        if any(location not in coordinates for location in traffic):
            raise ValueError("Traffic belongs to a tile outside the mesh")
        self.width, self.height = width, height
        self.stats = Stats(rank_map, record_grants)
        self.tiles = {
            (x, y): Tile(x, y, rank_map, traffic.get((x, y), ()), fifo_depth,
                         arbiter, ni_depth, consume_interval, self.stats, stamper)
            for y in range(height) for x in range(width)
        }
        for (x, y), tile in self.tiles.items():
            for port, (dx, dy) in OFFSETS.items():
                neighbor = self.tiles.get((x + dx, y + dy))
                if neighbor is not None:
                    tile.router.neighbors[port] = neighbor.router
        self.cycle = 0
        self._packet_ids = count()

    def step(self):
        """Advance one cycle: generate+inject, plan all grants, then commit."""
        for tile in self.tiles.values():
            tile.prepare_cycle(self.cycle, self._packet_ids)

        # Every router plans from the same state, before any FIFO changes.
        plans = [(tile, tile.router.plan_transfers()) for tile in self.tiles.values()]
        transfers = []
        for tile, grants in plans:
            for output, input_port in grants:
                packet = tile.router.take(output, input_port)
                if self.stats.record_grants:
                    to = ("NI" if output == "L"
                          else str(tile.router.neighbors[output].coordinate))
                    self.stats.grants.append(Grant(
                        self.cycle, len(transfers), tile.coordinate, input_port,
                        output, to, packet.pid, packet.tenant))
                self.stats.count_link(self.cycle, tile.coordinate, output)
                transfers.append((tile, output, packet))

        for tile, output, packet in transfers:
            if output == "L":
                tile.network_interface.receive(packet, self.cycle + 1)
            else:
                tile.router.neighbors[output].inputs[OPPOSITE[output]].append(packet)

        self.cycle += 1
        for tile in self.tiles.values():
            tile.clock = self.cycle

    def run(self, cycles):
        if cycles < 0:
            raise ValueError("Cycle count must be nonnegative")
        for _ in range(cycles):
            self.step()

    def in_flight(self):
        """Packets generated but not yet delivered (queued in NIs or routers)."""
        return len(self.stats.generated) - len(self.stats.delivered)

    def summary(self, start=0, end=None):
        """Per-tenant metrics; the window defaults to every cycle run so far.
        Adds ni_backlog: messages still waiting in the tenant's NI queues now."""
        result = self.stats.summary(start, self.cycle if end is None else end)
        backlog = Counter(entry[0] for tile in self.tiles.values()
                          for entry in tile.network_interface.injection_queue)
        for tenant, metrics in result.items():
            metrics["ni_backlog"] = backlog[tenant]
        return result


if __name__ == "__main__":
    mapping = {("A", 0): (0, 0), ("A", 1): (3, 3)}
    mesh = Mesh(4, 4, mapping, {(0, 0): [TrafficEvent(0, "A", 0, 1)]})
    mesh.run(10)
    for packet, arrival in mesh.stats.delivered:
        print(f"Packet {packet.pid}: {packet.src} -> {packet.dst}; "
              f"injected at {packet.inject_cycle}, received at {arrival}")
