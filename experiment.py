"""One configuration object -> one simulation run -> per-tenant results.

    from experiment import Config, run
    result = run(Config(policy="wvc", rate=0.6))
    print(result.rows)        # one dict per tenant (spec CSV columns + extras)
    print(result.fairness)    # Jain's index etc. over accepted_per_slice

Command line: see sim.py.
"""

import csv
from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Optional, Union

from tile import (ARBITERS, Mesh, VirtualClockStamper, bernoulli_traffic,
                  load_grid, random_allocation)


@dataclass
class Config:
    """Every parameter of a run. Defaults follow the phase-1 spec."""

    # Mesh and buffers
    width: int = 8
    height: int = 8
    buf_depth: int = 4                 # router input FIFO depth
    ni_depth: int = 4                  # NI inbound FIFO depth
    consume_interval: int = 1          # compute stub drains inbound every N cycles

    # Tenants and allocation
    tenants: dict = field(default_factory=lambda: {"A": 4, "B": 12, "C": 16, "D": 32})
    allocation: str = "random"         # "random" or a path to a grid file
    alloc_seed: int = 0                # placement seed for "random"

    # Workload
    pattern: str = "uniform"           # uniform | ring | rank0_to_last
    rate: Union[float, dict] = 0.5     # per slice per cycle, or {tenant: rate}
    seed: int = 1                      # traffic seed

    # Arbitration
    policy: str = "rr"                 # rr | oldest | wvc
    vc_scope: str = "tenant"           # wvc: one clock per tenant or per slice
    vc_period: int = 8                 # wvc: C in VC <- max(now, VC) + C / w
    weights: Optional[dict] = None     # wvc: default w_j = k_j

    # Timing
    warmup: int = 1000
    measure: int = 10000

    # Output
    record_grants: bool = False        # needed for the grant trace


@dataclass
class Result:
    config: Config
    rank_map: dict
    rows: list            # one dict per tenant
    fairness: dict
    links: dict           # {(router_xy, port): utilization}
    mesh: Mesh


def build(config):
    """Create the mesh for a configuration (not run yet)."""
    if config.allocation == "random":
        width, height = config.width, config.height
        rank_map = random_allocation(width, height, config.tenants, config.alloc_seed)
    else:
        rank_map, width, height = load_grid(config.allocation)
    if config.policy not in ARBITERS:
        raise ValueError(f"policy must be one of {sorted(ARBITERS)}")
    slices = Counter(tenant for tenant, _ in rank_map)
    stamper = None
    if config.policy == "wvc":
        stamper = VirtualClockStamper(slices, config.weights, config.vc_scope,
                                      config.vc_period)
    traffic = bernoulli_traffic(rank_map, config.rate, config.seed,
                                pattern=config.pattern)
    mesh = Mesh(width, height, rank_map, traffic, fifo_depth=config.buf_depth,
                arbiter=ARBITERS[config.policy], ni_depth=config.ni_depth,
                consume_interval=config.consume_interval, stamper=stamper,
                record_grants=config.record_grants)
    start, end = config.warmup, config.warmup + config.measure
    mesh.stats.link_window = (start, end)
    return mesh, rank_map


def jain(values):
    """Jain's fairness index: 1 = all equal, 1/n = one gets everything."""
    values = [v for v in values if v is not None]
    if not values or not any(values):
        return None
    return sum(values) ** 2 / (len(values) * sum(v * v for v in values))


def fairness(rows):
    shares = [r["accepted_per_slice"] for r in rows]
    mean = sum(shares) / len(shares)
    return {
        "jain": jain(shares),
        "min_max": min(shares) / max(shares) if max(shares) else None,
        "max_dev": max(abs(s - mean) for s in shares) / mean if mean else None,
    }


def run(config):
    mesh, rank_map = build(config)
    start, end = config.warmup, config.warmup + config.measure
    mesh.run(end)
    rows = []
    for tenant, metrics in mesh.summary(start, end).items():
        row = {"tenant": tenant, **metrics}
        row["norm_share"] = None
        rows.append(row)
    mean = sum(r["accepted_per_slice"] for r in rows) / len(rows)
    for row in rows:
        row["norm_share"] = row["accepted_per_slice"] / mean if mean else None
    return Result(config, rank_map, rows, fairness(rows),
                  mesh.stats.link_utilization(), mesh)


# --------------------------------------------------------------------------
# CSV helpers
# --------------------------------------------------------------------------

SPEC_COLUMNS = ["tenant", "slices", "offered", "accepted", "accepted_per_slice",
                "lat_avg", "lat_p99", "src_queue_avg"]
EXTRA_COLUMNS = ["lat_total_avg", "ni_backlog", "norm_share"]
CONFIG_COLUMNS = ["policy", "vc_scope", "vc_period", "allocation", "alloc_seed",
                  "pattern", "rate", "seed", "warmup", "measure"]


def config_columns(config):
    values = asdict(config)
    out = {key: values[key] for key in CONFIG_COLUMNS}
    if isinstance(out["rate"], dict):
        out["rate"] = ";".join(f"{t}={r}" for t, r in sorted(out["rate"].items()))
    return out


def tenant_csv_rows(result, extra=None):
    """Rows for the per-tenant CSV: spec columns, extras, then the config."""
    out = []
    for row in result.rows:
        line = {key: row[key] for key in SPEC_COLUMNS + EXTRA_COLUMNS}
        line.update(config_columns(result.config))
        line.update(extra or {})
        out.append(line)
    return out


def write_csv(path, rows):
    if not rows:
        return
    with open(path, "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_links(path, links):
    with open(path, "w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["router_x", "router_y", "out_port", "utilization"])
        for ((x, y), port), util in links.items():
            writer.writerow([x, y, port, f"{util:.4f}"])
