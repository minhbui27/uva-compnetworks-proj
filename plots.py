"""Make the presentation figures from results/*.csv.

  python3 plots.py            # uses results/<suite>.csv
  python3 plots.py --quick    # uses results/<suite>_quick.csv

Writes figures/*.png and results/summary.md (key numbers as tables);
with --quick, figures/quick/*.png and results/summary_quick.md.
"""

import csv
import os
import statistics as st
import sys
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

from experiment import Config  # noqa: E402
from tile import load_grid, random_allocation  # noqa: E402

# ---- style ---------------------------------------------------------------
SURFACE, INK, INK2, MUTED = "#fcfcfb", "#0b0b0b", "#52514e", "#898781"
GRID, AXIS = "#e1e0d9", "#c3c2b7"
# Policies: categorical slots in fixed order; contiguous variants dashed.
POLICY = {
    "rr":             ("Round-robin",            "#2a78d6", "-"),
    "oldest":         ("Oldest-first",           "#eb6834", "-"),
    "wvc":            ("WVC",                    "#1baf7a", "-"),
    "rr contiguous":  ("Round-robin, contiguous", "#eda100", "--"),
    "wvc contiguous": ("WVC, contiguous",        "#e87ba4", "--"),
}
# Tenants are ordered by size, so they use one ordinal blue ramp (light = small).
TENANT_COLOR = {"A": "#86b6ef", "B": "#3987e5", "C": "#1c5cab", "D": "#0d366b"}
TENANT_SIZE = Config().tenants

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE, "font.family": "sans-serif",
    "font.size": 11, "axes.edgecolor": AXIS, "axes.labelcolor": INK2,
    "axes.titlecolor": INK, "axes.titlesize": 12, "axes.titleweight": "bold",
    "xtick.color": MUTED, "ytick.color": MUTED, "xtick.labelcolor": INK2,
    "ytick.labelcolor": INK2, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.6, "axes.spines.top": False, "axes.spines.right": False,
    "legend.frameon": False, "legend.labelcolor": INK2, "lines.linewidth": 2,
    "lines.markersize": 6,
})

SUFFIX = "_quick" if "--quick" in sys.argv else ""


def load(suite):
    path = f"results/{suite}{SUFFIX}.csv"
    if not os.path.exists(path):
        print(f"skip {suite}: {path} not found")
        return None
    rows = list(csv.DictReader(open(path)))
    for r in rows:
        for k, v in r.items():
            try:
                r[k] = float(v)
            except (TypeError, ValueError):
                pass
    return rows


def save(fig, name):
    folder = "figures/quick" if SUFFIX else "figures"   # --quick never overwrites
    os.makedirs(folder, exist_ok=True)
    path = f"{folder}/{name}.png"
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print("wrote", path)


def runs(rows, *keys):
    """Group tenant rows into runs: {(keys..., seed, alloc_seed): [rows]}."""
    out = defaultdict(list)
    for r in rows:
        out[tuple(r[k] for k in keys) + (r["seed"], r["alloc_seed"])].append(r)
    return out


def end_labels(ax, x, items, gap):
    """Direct labels at line ends, nudged apart so they never overlap.
    items: [(y, text)]."""
    placed = []
    for y, text in sorted(items):
        if placed and y - placed[-1] < gap:
            y = placed[-1] + gap
        placed.append(y)
        ax.text(x, y, text, va="center", fontsize=9, color=INK2)


def band(ax, xs, groups, color, style, label):
    means = [st.mean(g) for g in groups]
    ax.fill_between(xs, [min(g) for g in groups], [max(g) for g in groups],
                    color=color, alpha=0.15, linewidth=0)
    ax.plot(xs, means, style, color=color, label=label, marker="o")
    return means


# ---- figures -------------------------------------------------------------

def fig_allocations():
    fig, axes = plt.subplots(1, 2, figsize=(9, 4.6))
    maps = [("Fragmented (random, seed 0)", random_allocation(8, 8, TENANT_SIZE, 0)),
            ("Contiguous reference", load_grid("allocations/contiguous_4_12_16_32.txt")[0])]
    for ax, (title, rank_map) in zip(axes, maps):
        ax.set_title(title)
        for (tenant, rank), (x, y) in rank_map.items():
            ax.add_patch(Rectangle((x + 0.04, y + 0.04), 0.92, 0.92,
                                   color=TENANT_COLOR[tenant], linewidth=0))
            ax.text(x + 0.5, y + 0.5, f"{tenant}{rank}", ha="center", va="center",
                    fontsize=7, color="#0b0b0b" if tenant == "A" else "#ffffff")
        ax.set_xlim(0, 8), ax.set_ylim(8, 0), ax.set_aspect("equal")
        ax.set_xticks([i + 0.5 for i in range(8)], range(8))
        ax.set_yticks([i + 0.5 for i in range(8)], range(8))
        ax.grid(False)
        ax.set_xlabel("x (east →)"), ax.set_ylabel("y (south ↓)")
    handles = [Patch(color=TENANT_COLOR[t], label=f"{t}: {k} slices")
               for t, k in TENANT_SIZE.items()]
    fig.legend(handles=handles, loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.04))
    save(fig, "0_allocations")


def fig_parking(rows):
    if not rows:
        return
    order = ["rr", "oldest", "WVC (tenant clock)", "WVC (slice clock)"]
    names = ["RR", "Oldest", "WVC\ntenant", "WVC\nslice"]
    fair = {"equal": {"A": 1 / 3, "B": 1 / 3, "C": 1 / 3},
            "B_weight4": {"A": 0.25, "B": 0.5, "C": 0.25}}
    titles = {"equal": "Each tenant rents 2 slices",
              "B_weight4": "B rents 4 slices (A, C rent 2)"}
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    width = 0.26
    for ax, scenario in zip(axes, ("equal", "B_weight4")):
        val = {(r["label"], r["tenant"]): r["accepted"] for r in rows
               if r["scenario"] == scenario}
        for j, tenant in enumerate("ABC"):
            xs = [i + (j - 1) * width for i in range(len(order))]
            ys = [val[(lab, tenant)] for lab in order]
            ax.bar(xs, ys, width, color=TENANT_COLOR[tenant], edgecolor=SURFACE,
                   linewidth=1.5, label=f"Tenant {tenant}")
            for x, y in zip(xs, ys):
                ax.text(x, y + 0.01, f"{y:.2f}".lstrip("0"), ha="center", fontsize=7,
                        color=INK2)
            for i in range(len(order)):  # weighted fair share marker
                x = i + (j - 1) * width
                ax.plot([x - width / 2, x + width / 2], [fair[scenario][tenant]] * 2,
                        color=INK, linewidth=1, linestyle=":")
        ax.set_xticks(range(len(order)), names)
        ax.set_title(titles[scenario])
        ax.set_ylim(0, 0.62)
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Throughput (packets/cycle)")
    h, lab = axes[0].get_legend_handles_labels()
    h.append(Line2D([], [], color=INK, linestyle=":", linewidth=1))
    lab.append("Weighted fair share")
    fig.legend(h, lab, loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.1))
    fig.suptitle("Parking lot: three flows share one link (4×4 mesh, saturated)",
                 color=INK, fontweight="bold", y=1.04)
    save(fig, "1_parking_lot")


def fig_per_tenant(rows):
    panels = ["rr", "oldest", "wvc", "rr contiguous"]
    fig, axes = plt.subplots(1, 4, figsize=(15, 3.8), sharey=True)
    top = max(r["accepted_per_slice"] for r in rows if r["label"] in panels)
    for ax, label in zip(axes, panels):
        sub = [r for r in rows if r["label"] == label]
        rates = sorted({r["rate"] for r in sub})
        ends = []
        for tenant in TENANT_SIZE:
            groups = [[r["accepted_per_slice"] for r in sub
                       if r["rate"] == x and r["tenant"] == tenant] for x in rates]
            means = band(ax, rates, groups, TENANT_COLOR[tenant], "-",
                         f"{tenant} ({TENANT_SIZE[tenant]} slices)")
            ends.append((means[-1], tenant))
        end_labels(ax, rates[-1] + 0.03, ends, gap=0.03 * top)
        ax.plot([0, 1], [0, 1], color=MUTED, linewidth=1, linestyle=":")
        ax.set_title(POLICY[label][0])
        ax.set_xlabel("Offered load (packets/slice/cycle)")
        ax.set_xlim(0, 1.12), ax.set_ylim(0, top * 1.08)
    axes[0].set_ylabel("Accepted throughput per slice")
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.1))
    fig.suptitle("Per-slice throughput by tenant (8×8; mean of 5 allocations, band = min–max)",
                 color=INK, fontweight="bold", y=1.03)
    save(fig, "2_per_tenant_throughput")


def fig_fairness(rows):
    grouped = runs(rows, "label", "rate")
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    metrics = [("fair_min_max", "Min / max per-slice throughput",
                "Fairness: worst tenant ÷ best tenant (1 = fair)"),
               ("fair_jain", "Jain's index", "Jain's fairness index (1 = fair)")]
    for ax, (key, ylabel, title) in zip(axes, metrics):
        for label, (name, color, style) in POLICY.items():
            rates = sorted({k[1] for k in grouped if k[0] == label})
            groups = [[g[0][key] for k, g in grouped.items()
                       if k[0] == label and k[1] == x] for x in rates]
            band(ax, rates, groups, color, style, name)
        ax.set_title(title), ax.set_ylabel(ylabel)
        ax.set_xlabel("Offered load (packets/slice/cycle)")
    axes[0].set_ylim(0.5, 1.02)
    axes[1].set_ylim(0.9, 1.002)
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=5, bbox_to_anchor=(0.5, -0.08))
    save(fig, "3_fairness_vs_load")


def per_run_totals(rows):
    out = defaultdict(list)
    for (label, rate, *_), g in runs(rows, "label", "rate").items():
        accepted = sum(r["accepted"] for r in g)
        slices = sum(r["slices"] for r in g)
        lat = sum(r["lat_avg"] * r["accepted"] for r in g) / accepted if accepted else 0
        out[(label, rate)].append({
            "throughput": accepted / slices,
            "lat": lat,
            "p99": max(r["lat_p99"] for r in g),
        })
    return out


def fig_throughput_latency(rows):
    totals = per_run_totals(rows)
    fig, axes = plt.subplots(1, 3, figsize=(16, 4))
    specs = [("throughput", "Accepted (packets/slice/cycle)", "Total network throughput"),
             ("lat", "Cycles", "Average network latency"),
             ("p99", "Cycles", "Worst tenant's p99 network latency")]
    for ax, (key, ylabel, title) in zip(axes, specs):
        for label, (name, color, style) in POLICY.items():
            rates = sorted(x for (lab, x) in totals if lab == label)
            groups = [[t[key] for t in totals[(label, x)]] for x in rates]
            band(ax, rates, groups, color, style, name)
        ax.set_title(title), ax.set_ylabel(ylabel)
        ax.set_xlabel("Offered load (packets/slice/cycle)")
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=5, bbox_to_anchor=(0.5, -0.08))
    save(fig, "4_throughput_latency")


def fig_aggressor(rows):
    if not rows:
        return
    labels = ["rr", "oldest", "wvc"]
    fig, axes = plt.subplots(2, 2, figsize=(12, 7.5))
    width = 0.26
    for col, aggressor in enumerate(("A", "D")):
        sub = [r for r in rows if r["aggressor"] == aggressor]
        for row_i, (key, ylabel) in enumerate(
                (("accepted_per_slice", "Accepted per slice"),
                 ("lat_total_avg", "Avg total latency (cycles, log)"))):
            ax = axes[row_i][col]
            for j, label in enumerate(labels):
                xs = [i + (j - 1) * width for i in range(4)]
                ys = [st.mean(r[key] for r in sub if r["label"] == label
                              and r["tenant"] == t) for t in TENANT_SIZE]
                ax.bar(xs, ys, width, color=POLICY[label][1], edgecolor=SURFACE,
                       linewidth=1.5, label=POLICY[label][0])
            ax.set_xticks(range(4), [f"{t} ({k})" + (" ← floods" if t == aggressor else "")
                                     for t, k in TENANT_SIZE.items()])
            ax.grid(axis="x", visible=False)
            ax.set_ylabel(ylabel)
            if key == "lat_total_avg":
                ax.set_yscale("log")
            else:
                ax.axhline(0.2, color=INK, linewidth=1, linestyle=":")
                ax.text(-0.45, 0.207, "victims offer 0.2", ha="left", va="bottom",
                        fontsize=8, color=INK2)
            if row_i == 0:
                ax.set_title(f"Tenant {aggressor} floods at rate 1.0, others offer 0.2")
    h, lab = axes[0][0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.02))
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    save(fig, "5_aggressor")


def fig_period(rows):
    if not rows:
        return
    grouped = runs(rows, "label", "vc_period")
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    styles = {"wvc tenant": ("WVC, tenant clock", "#1baf7a", "-"),
              "wvc slice": ("WVC, slice clock", "#1baf7a", "--")}
    rr = [g for k, g in grouped.items() if k[0] == "rr"]
    for ax, key, ylabel in ((axes[0], "fair_min_max", "Min / max per-slice throughput"),
                            (axes[1], "total", "Total throughput (packets/slice/cycle)")):
        def value(g):
            if key == "total":
                return sum(r["accepted"] for r in g) / sum(r["slices"] for r in g)
            return g[0][key]
        for label, (name, color, style) in styles.items():
            periods = sorted({k[1] for k in grouped if k[0] == label})
            groups = [[value(g) for k, g in grouped.items()
                       if k[0] == label and k[1] == p] for p in periods]
            band(ax, periods, groups, color, style, name)
        ax.axhline(st.mean(value(g) for g in rr), color=POLICY["rr"][1], linewidth=1.5,
                   linestyle=":", label="Round-robin")
        ax.set_xscale("log", base=2)
        ax.set_xlabel("WVC period C (cycles)"), ax.set_ylabel(ylabel)
    axes[0].set_title("Fairness vs C (8×8, offered 0.6)")
    axes[1].set_title("Throughput vs C")
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.08))
    save(fig, "6_wvc_period")


def fig_scaling(rows):
    """Fairness, throughput and tail latency vs mesh size (saturated)."""
    if not rows:
        return
    grouped = runs(rows, "label", "tiles")
    sizes = sorted({k[1] for k in grouped})
    labels = [f"{int(t ** 0.5)}×{int(t ** 0.5)}\n({int(t)})" for t in sizes]
    xs = list(range(len(sizes)))                     # evenly spaced sizes

    def metric(g, key):
        if key == "thr":
            return sum(r["accepted"] for r in g) / sum(r["slices"] for r in g)
        if key == "p99":
            return max(r["lat_p99"] for r in g)
        return g[0][key]

    specs = [("fair_min_max", "Fairness: worst ÷ best tenant (1 = fair)",
              "Fairness vs mesh size"),
             ("thr", "Accepted (packets/slice/cycle)", "Throughput per slice"),
             ("p99", "Cycles", "Worst tenant's p99 network latency")]
    fig, axes = plt.subplots(1, 3, figsize=(16, 4))
    for ax, (key, ylabel, title) in zip(axes, specs):
        for label in ("rr", "oldest", "wvc"):
            name, color, style = POLICY[label]
            groups = [[metric(g, key) for k, g in grouped.items()
                       if k[0] == label and k[1] == t] for t in sizes]
            band(ax, xs, groups, color, style, name)
        ax.set_xticks(xs, labels)
        ax.set_title(title), ax.set_ylabel(ylabel)
        ax.set_xlabel("Mesh size (tiles)")
    axes[0].set_ylim(0.5, 1.02)
    axes[0].annotate("4×4: tenant A has 1 slice,\nnever uses the network",
                     xy=(0, 0.6), xytext=(0.35, 0.53), fontsize=9, color=INK2,
                     arrowprops=dict(arrowstyle="-", color=MUTED, linewidth=0.8))
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.16))
    save(fig, "7_scaling")


def scaling_md(rows):
    if not rows:
        return []
    grouped = runs(rows, "label", "tiles")
    lines = ["## Mesh-size scaling (offered 1.0, saturated; mean of 5 allocations)", "",
             "| mesh | policy | min/max | Jain | max dev | throughput/slice | worst p99 |",
             "|---|---|---|---|---|---|---|"]
    for t in sorted({k[1] for k in grouped}):
        for label in ("rr", "oldest", "wvc"):
            gs = [g for k, g in grouped.items() if k[0] == label and k[1] == t]
            n = int(t ** 0.5)
            thr = st.mean(sum(r["accepted"] for r in g) / sum(r["slices"] for r in g)
                          for g in gs)
            lines.append(
                f"| {n}×{n} | {POLICY[label][0]} | "
                f"{st.mean(g[0]['fair_min_max'] for g in gs):.3f} | "
                f"{st.mean(g[0]['fair_jain'] for g in gs):.4f} | "
                f"{100 * st.mean(g[0]['fair_max_dev'] for g in gs):.1f}% | "
                f"{thr:.3f} | {st.mean(max(r['lat_p99'] for r in g) for g in gs):.0f} |")
    return lines + [""]


# ---- summary tables --------------------------------------------------------

def summary_md(parking, sweep, aggressor, period, scaling=None):
    lines = ["# Key numbers", ""]
    if parking:
        lines += ["## Parking lot (throughput, packets/cycle)", "",
                  "| scenario | policy | A | B | C |", "|---|---|---|---|---|"]
        for scen in ("equal", "B_weight4"):
            for lab in ("rr", "oldest", "WVC (tenant clock)", "WVC (slice clock)"):
                v = {r["tenant"]: r["accepted"] for r in parking
                     if r["scenario"] == scen and r["label"] == lab}
                lines.append(f"| {scen} | {lab} | {v['A']:.3f} | {v['B']:.3f} | {v['C']:.3f} |")
        lines.append("")
    if sweep:
        grouped = runs(sweep, "label", "rate")
        totals = per_run_totals(sweep)
        lines += ["## 8×8 sweep (mean over 5 seeds; spread = per-slice throughput "
                  "min/max across tenants)", "",
                  "| offered | policy | min/max | Jain | max dev from mean | "
                  "throughput/slice | avg lat | worst p99 |",
                  "|---|---|---|---|---|---|---|---|"]
        for rate in sorted({k[1] for k in grouped}):
            if rate not in (0.3, 0.4, 0.6, 1.0):
                continue
            for label in POLICY:
                gs = [g for k, g in grouped.items() if k[0] == label and k[1] == rate]
                if not gs:
                    continue
                t = totals[(label, rate)]
                lines.append(
                    f"| {rate} | {POLICY[label][0]} | "
                    f"{st.mean(g[0]['fair_min_max'] for g in gs):.3f} | "
                    f"{st.mean(g[0]['fair_jain'] for g in gs):.4f} | "
                    f"{100 * st.mean(g[0]['fair_max_dev'] for g in gs):.1f}% | "
                    f"{st.mean(x['throughput'] for x in t):.3f} | "
                    f"{st.mean(x['lat'] for x in t):.1f} | "
                    f"{st.mean(x['p99'] for x in t):.0f} |")
        lines.append("")
    if aggressor:
        lines += ["## Aggressor (accepted per slice / avg total latency, mean of 5 seeds)", "",
                  "| aggressor | policy | " + " | ".join(TENANT_SIZE) + " |",
                  "|---|---|" + "---|" * len(TENANT_SIZE)]
        for agg in ("A", "D"):
            for lab in ("rr", "oldest", "wvc"):
                cells = []
                for t in TENANT_SIZE:
                    g = [r for r in aggressor if r["aggressor"] == agg
                         and r["label"] == lab and r["tenant"] == t]
                    cells.append(f"{st.mean(r['accepted_per_slice'] for r in g):.3f} / "
                                 f"{st.mean(r['lat_total_avg'] for r in g):.0f}")
                lines.append(f"| {agg} | {lab} | " + " | ".join(cells) + " |")
        lines.append("")
    if period:
        grouped = runs(period, "label", "vc_period")
        lines += ["## WVC period sweep (offered 0.6; min/max, total throughput/slice)", "",
                  "| clock | C | min/max | throughput/slice |", "|---|---|---|---|"]
        for label in ("wvc tenant", "wvc slice", "rr"):
            for p in sorted({k[1] for k in grouped if k[0] == label}):
                gs = [g for k, g in grouped.items() if k[0] == label and k[1] == p]
                thr = st.mean(sum(r["accepted"] for r in g) / sum(r["slices"] for r in g)
                              for g in gs)
                name = "RR (reference)" if label == "rr" else label
                cval = "-" if label == "rr" else int(p)
                lines.append(f"| {name} | {cval} | "
                             f"{st.mean(g[0]['fair_min_max'] for g in gs):.3f} | {thr:.3f} |")
    lines += [""] + scaling_md(scaling)
    path = f"results/summary{SUFFIX}.md"
    open(path, "w").write("\n".join(lines) + "\n")
    print("wrote", path)


def main():
    parking, sweep = load("parking"), load("sweep")
    aggressor, period = load("aggressor"), load("period")
    scaling = load("scaling")
    fig_allocations()
    fig_parking(parking)
    if sweep:
        fig_per_tenant(sweep)
        fig_fairness(sweep)
        fig_throughput_latency(sweep)
    fig_aggressor(aggressor)
    fig_period(period)
    fig_scaling(scaling)
    summary_md(parking, sweep, aggressor, period, scaling)


if __name__ == "__main__":
    main()
