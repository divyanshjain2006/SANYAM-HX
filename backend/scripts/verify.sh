#!/usr/bin/env bash
# Run the already provisioned verification suite. No package installation or downloads.
set -euo pipefail
cd "$(dirname "$0")/../.."
python=.venv/bin/python
unset PYTHONPATH NODE_PATH SANYAM_CANONICALIZE
unset PYTEST_ADDOPTS PYTEST_PLUGINS PYTHONOPTIMIZE NODE_OPTIONS
export PYTHONDONTWRITEBYTECODE=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
export PYTHONHASHSEED=0
export HYPOTHESIS_STORAGE_DIRECTORY="${TMPDIR:-/tmp}/sanyam-hypothesis"
ruff_paths=(backend/app backend/scientific_core backend/scripts backend/tests contracts/api/v1/check_examples.py validation/contracts)
printf 'Verification runtime\n'
"$python" --version
node --version
npm --version
case "${1:-}" in
    "") "$python" -B backend/scripts/check_repository.py --head
        "$python" -B backend/scripts/check_repository.py --staged ;;
    --snapshot) printf 'Git checks run before creating this archive snapshot.\n'
        test "$(id -u)" -ne 0
        "$python" -B backend/scripts/verify_environment.py ;;
    *) printf 'Usage: bash backend/scripts/verify.sh [--snapshot]\n' >&2; exit 2 ;;
esac
"$python" -I -B backend/scripts/install_scientific_core.py --check
"$python" -B -m pip --disable-pip-version-check check
# The hosted snapshot runs with a read-only repository.
"$python" -B -m ruff check --no-cache "${ruff_paths[@]}"
"$python" -B -m ruff format --check --no-cache "${ruff_paths[@]}"
"$python" -B contracts/api/v1/check_examples.py --formal
"$python" -B -m pytest -p pytest_cov.plugin -p hypothesis.extra.pytestplugin --capture=tee-sys \
    --require-offline-tests -m 'not (performance or external or live_data)' \
    --cov=backend/app --cov=backend/scientific_core --cov=backend/scripts --cov=validation/contracts \
    --cov=contracts/api/v1 --cov-report=
printf '\nProduction scientific-core coverage\n'
"$python" -B -m coverage report --include='*/backend/scientific_core/*'
printf '\nProduction application coverage\n'
"$python" -B -m coverage report --include='*/backend/app/*'
printf '\nVerification-code coverage\n'
"$python" -B -m coverage report --omit='*/backend/scientific_core/*,*/backend/app/*'
npm --prefix validation/contracts test
node validation/contracts/categorical_order.cjs
