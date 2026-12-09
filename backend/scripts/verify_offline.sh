#!/usr/bin/env bash
# Provision from a committed snapshot, then execute without a Docker network.
set -euo pipefail
cd "$(dirname "$0")/../.."
if ! command -v docker >/dev/null || ! docker info >/dev/null 2>&1; then
    printf 'Blocked: an available Docker daemon is required for OS network isolation.\n' >&2
    exit 3
fi
if [[ -n "$(git status --porcelain)" ]]; then
    printf 'Blocked: use a clean committed checkout for the isolated verification snapshot.\n' >&2
    exit 3
fi
revision=$(git rev-parse HEAD)
echo "Committed verification revision: $revision"
# Execute the security gate before any committed files enter the build context.
python3 -B backend/scripts/check_repository.py --head
scratch=$(mktemp -d "${TMPDIR:-/tmp}/sanyam-offline.XXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
mkdir "$scratch/source"
git archive "$revision" -- pyproject.toml backend/app backend/scientific_core backend/scripts backend/tests backend/requirements \
    contracts validation/contracts docs/api docs/requirements |
    tar -xf - -C "$scratch/source"
docker build --platform linux/amd64 --progress plain --pull \
    --label "org.opencontainers.image.revision=$revision" --iidfile "$scratch/image-id" \
    --file "$scratch/source/validation/contracts/Dockerfile.offline" "$scratch/source"
image=$(cat "$scratch/image-id")
docker image inspect --format 'Verification image: {{.Id}}; OS: {{.Os}}; arch: {{.Architecture}}; user: {{.Config.User}}' "$image"
echo 'Executing with Docker network=none, pull=never, a read-only root and no host mounts.'
docker run --rm --platform linux/amd64 --pull never --network none --read-only \
    --tmpfs /tmp:rw,nosuid,nodev,mode=1777 --cap-drop ALL --security-opt no-new-privileges \
    --entrypoint /bin/bash "$image" backend/scripts/verify.sh --snapshot
