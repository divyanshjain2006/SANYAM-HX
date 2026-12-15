"""Server-owned execution-origin convention for new synthetic run recipes."""

from backend.scientific_core.identity import recipe_id

from .attempt_inputs import ALG01_METHOD

ORIGIN_FIELD = "execution_origin_v1"
FIXTURE_SIMULATION = "FIXTURE_SIMULATION"
ALG01_COMPUTED = "ALG01_COMPUTED"


def execution_origin(method: tuple[str, str], profile: str) -> str | None:
    if method == ALG01_METHOD and profile == "verified-method":
        return ALG01_COMPUTED
    if method != ALG01_METHOD and profile == "synthetic":
        return FIXTURE_SIMULATION
    return None


def validate_execution_origin(view: dict) -> None:
    """Keep legacy runs readable and reject inconsistent newly marked recipes."""
    run = view["run"]
    parameters = run.get("execution_parameters", {})
    if ORIGIN_FIELD not in parameters:
        return
    configuration = view["configuration"]
    method = configuration["algorithm"], configuration["algorithm_version"]
    expected = execution_origin(method, parameters.get("publication_profile", ""))
    if (
        expected is None
        or parameters[ORIGIN_FIELD] != expected
        or run["data_origin"] != "SYNTHETIC"
        or run["algorithm_versions"] != {method[0]: method[1]}
        or run["recipe_id"] != recipe_id(run)
    ):
        raise ValueError("Execution origin disagrees with the immutable run recipe.")
    if expected == ALG01_COMPUTED and run["status"] == "COMPLETED":
        expected_refs = {
            f"{run['run_id']}:{kind}"
            for kind in ("scientific-result", "method-provenance", "output-manifest")
        }
        if not expected_refs <= {item["ref"] for item in run["outputs"]}:
            raise ValueError("Completed ALG-01 execution is missing publication evidence.")
