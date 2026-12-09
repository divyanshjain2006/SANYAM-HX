#!/usr/bin/env bash
# Run frontend lint, tests with coverage, and production build offline using already-installed dependencies.
set -euo pipefail
cd "$(dirname "$0")/../.."

echo "Frontend verification runtime"
node --version
npm --prefix frontend --version >/dev/null && npm --version

if [[ "${1:-}" == "--readonly" ]]; then
  scratch=$(mktemp -d "${TMPDIR:-/tmp}/sanyam-frontend-check.XXXXXX")
  trap 'rm -rf -- "$scratch"' EXIT
  export VITE_CACHE_DIR="${VITE_CACHE_DIR:-$scratch/vite-cache}"
  export ESLINT_USE_FLAT_CONFIG=true
  ./frontend/node_modules/.bin/eslint frontend/ --no-cache
  ./frontend/node_modules/.bin/vitest run \
    --root frontend \
    --configLoader native \
    --coverage \
    --coverage.reportsDirectory="$scratch/coverage"
  ./frontend/node_modules/.bin/vite build frontend \
    --configLoader native \
    --outDir "$scratch/dist"
else
  npm --prefix frontend run lint
  npm --prefix frontend run test:coverage
  npm --prefix frontend run build
fi
