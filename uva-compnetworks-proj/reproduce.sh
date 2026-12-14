#!/usr/bin/env bash
# Reproduce every result in the report, in order. Run from the repository root.
#   ./reproduce.sh          full run (~25 min on 16 cores, see README)
#   ./reproduce.sh --quick  smoke test: short windows, no scaling suite (~3 min)
set -euo pipefail
cd "$(dirname "$0")"
QUICK=""
# Parallel simulations; each needs ~100-200 MB (scaling suite: ~750 MB).
# Lower this on machines with little free memory: WORKERS=4 ./reproduce.sh
WORKERS="${WORKERS:-$(nproc)}"
[[ "${1:-}" == "--quick" ]] && QUICK="--quick"

echo "== 1. Simulator unit and acceptance tests"
python3 -m unittest test_tile

echo "== 2. Evaluation suites (parking, sweep, aggressor, period)"
python3 run_experiments.py $QUICK --workers "$WORKERS"

if [[ -z "$QUICK" ]]; then
  echo "== 3. Mesh-size scaling suite (memory-heavy, 3 workers)"
  python3 run_experiments.py scaling --workers 3
fi

echo "== 4. Figures and summary tables"
python3 plots.py $QUICK

echo "== 5. RTL tests (needs cocotb + Icarus, e.g. from oss-cad-suite)"
# cocotb usually lives in oss-cad-suite's own Python; override with HW_PYTHON=...
HW_PYTHON="${HW_PYTHON:-}"
for py in python3 "$HOME/oss-cad-suite/py3bin/python3"; do
  [[ -z "$HW_PYTHON" ]] && "$py" -c "import cocotb" 2>/dev/null && HW_PYTHON="$py"
done
if [[ -n "$HW_PYTHON" ]] && command -v iverilog >/dev/null; then
  "$HW_PYTHON" hw/run_tests.py
else
  echo "   skipped: cocotb/iverilog not found (see README, 'Hardware')"
fi
