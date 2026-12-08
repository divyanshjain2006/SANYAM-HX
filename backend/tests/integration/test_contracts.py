"""Execute the existing independent verification suites under pytest."""

import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.integration
@pytest.mark.contract
@pytest.mark.scientific
@pytest.mark.parametrize(
    ("script", "entry_point"),
    [
        ("validation/contracts/conformance.py", "verify"),
        ("validation/contracts/identity_vectors.py", "verify"),
        ("validation/contracts/scientific_invariants.py", "verify"),
        ("contracts/api/v1/check_examples.py", "main"),
    ],
)
def test_contract_verifier(script, entry_point, capsys):
    runpy.run_path(str(ROOT / script))[entry_point]()
    # Contract-level case totals remain visible with pytest --capture=tee-sys.
    print(capsys.readouterr().out, end="")
