"""Build the RTL with Icarus Verilog and run the cocotb tests.

Run with oss-cad-suite's Python (it has cocotb):
    ~/oss-cad-suite/py3bin/python3 hw/run_tests.py          # from network_tile_v3/
or  ~/oss-cad-suite/py3bin/python3 run_tests.py             # from hw/

Each (module, parameters) pair is a separate build in hw/sim_build/.
"""

import os
import sys
from pathlib import Path

import xml.etree.ElementTree as ET

from cocotb_tools.runner import get_runner

HW = Path(__file__).resolve().parent
RTL, TB, V3 = HW / "rtl", HW / "tb", HW.parent

# (top module, sources, test module, parameters, test functions)
RUNS = [
    ("rr_arbiter", ["rr_arbiter.sv"], "test_rr_arbiter", {"N": 5}, None),
    ("min_arbiter", ["min_arbiter.sv", "min_node.sv"], "test_min_arbiter", {"W": 16}, None),
    ("min_arbiter", ["min_arbiter.sv", "min_node.sv"], "test_min_arbiter", {"W": 8}, None),
    ("vc_stamper", ["vc_stamper.sv"], "test_vc_stamper", {"W": 32, "NOW_STEP": 1},
     ["test_directed"]),
    ("vc_stamper", ["vc_stamper.sv"], "test_vc_stamper", {"W": 32, "NOW_STEP": 4},
     ["test_random_vs_python"]),
    ("vc_stamper", ["vc_stamper.sv"], "test_vc_stamper", {"W": 8, "NOW_STEP": 1},
     ["test_wraparound"]),
    # Synthesis wrappers (SCLK / RST, registered inputs and outputs)
    ("rr_arbiter_top", ["rr_arbiter.sv", "rr_arbiter_top.sv"], "test_tops", {"N": 5},
     ["test_rr_arbiter_top"]),
    ("min_arbiter_top", ["min_arbiter.sv", "min_node.sv", "min_arbiter_top.sv"],
     "test_tops", {"W": 16}, ["test_min_arbiter_top"]),
    ("vc_stamper_top", ["vc_stamper.sv", "vc_stamper_top.sv"], "test_tops",
     {"W": 32, "NOW_STEP": 4}, ["test_vc_stamper_top"]),
    # Hardcoded, self-contained synthesis files (hw/synth/); no parameters,
    # so the dict below only tells the test which widths the file has.
    ("rr_arbiter_top", ["../synth/rr_arbiter_top.sv"], "test_tops", {}, ["test_rr_arbiter_top"]),
    ("min_arbiter_w16_top", ["../synth/min_arbiter_w16_top.sv"], "test_tops", {"W": 16},
     ["test_min_arbiter_top"]),
    ("min_arbiter_w32_top", ["../synth/min_arbiter_w32_top.sv"], "test_tops", {"W": 32},
     ["test_min_arbiter_top"]),
    ("vc_stamper_top", ["../synth/vc_stamper_top.sv"], "test_tops", {"NOW_STEP": 96},
     ["test_vc_stamper_top"]),
]


def count(results_xml):
    """(passed, failed) from a cocotb results file; skipped tests don't count."""
    passed = failed = 0
    for case in ET.parse(results_xml).iter("testcase"):
        if case.find("skipped") is not None:
            continue
        if case.find("failure") is not None or case.find("error") is not None:
            failed += 1
        else:
            passed += 1
    return passed, failed


def main():
    # Test modules (tb/) and tile.py (network_tile_v3/) must be importable.
    # The cocotb runner passes sys.path on to the simulator as PYTHONPATH.
    sys.path[:0] = [str(TB), str(V3)]
    runner = get_runner("icarus")
    total = failed = 0
    for top, sources, module, params, tests in RUNS:
        synth = sources[0].startswith("../synth/")
        tag = ("synth_" if synth else "") + top + "_" + "_".join(f"{k}{v}" for k, v in params.items())
        build_dir = HW / "sim_build" / tag
        runner.build(sources=[RTL / s for s in sources], hdl_toplevel=top,
                     parameters={} if synth else params, build_dir=build_dir, always=True,
                     timescale=("1ns", "1ps"))
        env = {k: str(v) for k, v in params.items()}
        results = runner.test(hdl_toplevel=top, test_module=module, testcase=tests,
                              build_dir=build_dir, test_dir=build_dir, extra_env=env)
        p, f = count(results)
        total, failed = total + p + f, failed + f
        print(f"== {tag}: {p}/{p + f} passed")
    print(f"\nTOTAL: {total - failed}/{total} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
