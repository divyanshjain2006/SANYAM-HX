# Python dependency policy

Task 004 uses Python's standard library, `venv`, and the pip bundled with the
selected interpreter. There are no third-party requirements or resolved locks
at this stage. The environment checker reports pytest and Ruff if present
because they are candidates for development and CI tooling.

| Group | Scope |
| --- | --- |
| Scientific core | Dependencies needed by approved scientific methods or shared domain types. Local processing must work without application services or network access. |
| Application backend | Future FastAPI, request validation, and persistence packages. The scientific core must be installable independently. |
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
