"""Property test for the existing versioned identity recipe."""

import json
from hashlib import sha256

import pytest
import rfc8785
from hypothesis import given, settings, strategies as st

from identity_vectors import parse_input
from scientific_invariants import key


@pytest.mark.scientific
@pytest.mark.contract
@pytest.mark.property
@settings(derandomize=True, database=None, deadline=None, max_examples=50)
@given(
    st.dictionaries(
        st.text(st.characters(exclude_categories=("Cs",)), max_size=12),
        st.integers(min_value=-(2**53 - 1), max_value=2**53 - 1),
        max_size=12,
    )
)
def test_reordering_configuration_object_keys_preserves_identity(parameters):
    reordered = dict(reversed(list(parameters.items())))
    preimage = parse_input(json.dumps(["config", "1", reordered], ensure_ascii=True))
    expected = "config:" + sha256(rfc8785.dumps(preimage)).hexdigest()
    assert key("config", parameters) == expected
