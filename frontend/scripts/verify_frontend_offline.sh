#!/usr/bin/env bash
# Build an isolated frontend verification image and run lint/tests/build with network disabled.
set -euo pipefail
cd "$(dirname "$0")/../.."

if ! command -v docker >/dev/null || ! docker info >/dev/null 2>&1; then
  printf 'Blocked: an available Docker daemon is required for OS network isolation.\n' >&2
  exit 3
fi

if [[ -n "$(git status --porcelain)" ]]; then
  printf 'Blocked: use a clean committed checkout for the isolated frontend verification snapshot.\n' >&2
  exit 3
fi

revision=$(git rev-parse HEAD)
echo "Committed frontend verification revision: $revision"
python3 -B backend/scripts/check_repository.py --head

scratch=$(mktemp -d "${TMPDIR:-/tmp}/sanyam-frontend-offline.XXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
mkdir "$scratch/source"
git archive "$revision" -- frontend contracts | tar -xf - -C "$scratch/source"

docker build --platform linux/amd64 --progress plain --pull \
  --label "org.opencontainers.image.revision=$revision" \
  --iidfile "$scratch/image-id" \
  --file "$scratch/source/frontend/Dockerfile.offline" \
  "$scratch/source"

image=$(cat "$scratch/image-id")
docker image inspect --format 'Frontend verification image: {{.Id}}; OS: {{.Os}}; arch: {{.Architecture}}; user: {{.Config.User}}' "$image"
echo "Executing frontend verification with Docker network=none, pull=never, read-only root."
docker run --rm --platform linux/amd64 --pull never --network none --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,mode=1777 \
  --cap-drop ALL --security-opt no-new-privileges \
  --entrypoint /bin/bash "$image" frontend/scripts/verify_frontend.sh --readonly
