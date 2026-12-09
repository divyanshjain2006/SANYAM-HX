# Python dependency policy

Task 004 uses Python's standard library, `venv`, and the pip bundled with the
selected interpreter. There are no third-party requirements or resolved locks
in Task 004. The current development lock is described below. The environment checker reports pytest and Ruff if present
because they are candidates for development and CI tooling.

| Group | Scope |
| --- | --- |
| Scientific core | Dependencies needed by approved scientific methods or shared domain types. Local processing must work without application services or network access. |
| Application backend | Local FastAPI runtime and Uvicorn. The scientific core remains independently installable. |
| Development and testing | Test, lint, and other developer tools. Add a tool when an approved workflow needs it. |
| Native scientific readers | Optional reader environments for approved HDF4, NetCDF, and other product support. Record the native runtime, enabled drivers, and verification fixtures. |
| Optional advanced research | Experiment-specific dependencies added after methodology and evaluation requirements are approved. |

When a group first needs third-party packages, document the justification and
declare each direct requirement in one authoritative input. Put shared
requirements in the owning group and compose environments from those inputs.
For each supported installation set, resolve the full dependency graph in the
target environment and commit the generated lock with exact direct and
transitive versions. Record the Python version, platform, resolver version, and
resolution command. Use hashes for the supported artifacts where available and
verify any lock in a fresh environment before relying on it. Record native
library versions separately when the Python package cannot pin them.

Frontend dependencies will use npm once the frontend task introduces
`package.json` and a generated `package-lock.json`. Use `npm ci` for installs
from that lock. Keep live-data credentials and data downloads out of the
default setup and test workflow.

## Task 008 development and validation lock (historical)

[development.in](development.in) declares direct verification dependencies.
[development.lock](development.lock) is the generated deployment input for
**verification environments only**. It contains the resolved direct and
transitive versions and SHA-256 hashes of the selected CPython 3.12 Intel
macOS (10.15+) and Linux x86-64 (glibc 2.28+) wheels. This lock is separate
from any scientific or application runtime. OpenAPI tooling brings in
Pydantic transitively for verification. No runtime design decision follows.
The [validation package](../../validation/contracts/package.json) owns
canonicalize and npm generated its separate lockfile.

To refresh the lock with package access approved, use CPython 3.12 on Intel
macOS and start with empty wheelhouses. The following procedure uses pip
26.2.2, the public package index and binary wheels. Review version/hash
changes and verify both targets on updates.

```sh
WHEEL_ROOT="$(mktemp -d)"
mkdir "$WHEEL_ROOT/mac" "$WHEEL_ROOT/linux"
.venv/bin/python -m pip --isolated download --no-cache-dir --only-binary=:all: \
  --index-url https://pypi.org/simple --dest "$WHEEL_ROOT/mac" -r backend/requirements/development.in
.venv/bin/python -B backend/scripts/lock_development.py "$WHEEL_ROOT/mac" > "$WHEEL_ROOT/resolved.txt"
.venv/bin/python -m pip --isolated download --no-cache-dir --only-binary=:all: \
  --index-url https://pypi.org/simple --implementation cp --python-version 3.12 --abi cp312 \
  --platform manylinux_2_28_x86_64 --platform manylinux2014_x86_64 \
  --platform manylinux_2_17_x86_64 --platform manylinux_2_5_x86_64 --platform manylinux1_x86_64 \
  --dest "$WHEEL_ROOT/linux" -r "$WHEEL_ROOT/resolved.txt"
.venv/bin/python -B backend/scripts/lock_development.py "$WHEEL_ROOT/mac" "$WHEEL_ROOT/linux" \
  > "$WHEEL_ROOT/development.lock"
diff -u backend/requirements/development.lock "$WHEEL_ROOT/development.lock"
npm --prefix validation/contracts install --package-lock-only --ignore-scripts --no-audit --no-fund --registry=https://registry.npmjs.org
```

The lock builder rejects divergent platform versions rather than silently
omitting target-specific resolution. The diff may report expected changes
(exit 1). After reviewing those changes, replace the checked-in lock with the
generated file and test installs using `--require-hashes --only-binary=:all:`.
Use `--no-index --find-links=<trusted wheelhouse>` if the wheels are already
provisioned. Use `npm ci --offline` only with a populated npm cache and the lock.

## Task 009 scientific runtime

[`scientific-core.in`](scientific-core.in) owns the core's direct dependencies.
The development input includes it. `jsonschema` checks the approved Draft
2020-12 schema, `referencing` supplies a registry with disabled remote
retrieval, and `rfc8785` implements the approved canonicalization. The
standard library covers records, timestamps, hashing, UUIDs and the CLI.

[`scientific-core.lock`](scientific-core.lock) is the exact seven-package
Python 3.12 runtime closure from the existing two-platform development lock.
The entries retain the verified wheel hashes. The development lock and npm
lock retain their existing versions. When updating, resolve the scientific
input separately with the same two-platform wheel and hash procedure, and
verify that the common entries agree with the composed development lock.

[Scientific runtime setup and verification](../scientific_core/README.md)


## Task 010B application and composed verification locks

[application.in](application.in) composes the scientific core and adds
FastAPI, the base Uvicorn HTTP server and its h11 parser. The request-target
adapter pins the existing Uvicorn 0.56.0 and h11 0.16.0 versions in the input.
[application.lock](application.lock)
contains that full runtime closure. FastAPI owns the ASGI routing and CORS
adapter. Uvicorn provides the local TCP listener. There are no framework
extras, database drivers, ORM, or exporter dependencies. The composed
[development.in](development.in) includes the application input plus HTTPX
for in-process ASGI HTTP verification and the existing verification tools.
Use [development.lock](development.lock) for verification environments.
The existing scientific lock and all of its versions and hashes are preserved.

Resolve with CPython 3.12.16 and pip 26.2.2 on Intel macOS, using binary-only
wheels from PyPI and the documented Linux x86-64 tags above. For this refresh,
an exact-version constraint list was extracted from the baseline development
lock with `awk '/^[a-z]/ { print $1 }'` to retain all existing versions.
For each input (`application.in` and `development.in`), resolve the native
wheelhouse with `pip download -r <input> -c <baseline-constraints>`, emit a
version-only list with `lock_development.py <mac-wheelhouse>`, and resolve
Linux with the same version list and platform tags used above. Generate each
hash lock with `lock_development.py --input <input-name> <mac-wheelhouse>
<linux-wheelhouse>`. Compare overlapping entries across all three locks and
verify the selected wheel hashes before provisioning.

Keep dependency provisioning separate from test execution. A provisioned
wheelhouse supports installation with `--no-index --find-links <wheelhouse>
--only-binary=:all: --require-hashes`. The hosted Docker image installs only
the composed lock during its build. Its verification container still runs
with networking disabled, a read-only root, no host mounts, and no image pull.
