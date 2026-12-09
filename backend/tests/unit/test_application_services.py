"""Focused local checks for cursor integrity and geographic display filtering."""

import pytest
from referencing.exceptions import Unresolvable

from backend.app.repositories.fixtures import FixtureRepository
from backend.app.schemas.contract import get_contract
from backend.app.services.catalog import position_in_bbox
from backend.app.services.errors import ProblemError
from backend.app.services.pagination import Pages

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("point", "bounds", "expected"),
    [
        ([-180, 0], [0, -1, 180, 1], True),
        ([-180, 1], [179, -1, -179, 1], True),
        ([-179, -1], [179, -1, -179, 1], True),
        ([179, 1], [179, -1, -179, 1], True),
        ([178.999, 0], [179, -1, -179, 1], False),
        ([-178.999, 0], [179, -1, -179, 1], False),
        ([-180, -1.001], [179, -1, -179, 1], False),
        ([0, 90], [-180, -90, 180, 90], True),
        (None, [-180, -90, 180, 90], False),
    ],
)
def test_crs84_seam_and_inclusive_bounds(point, bounds, expected):
    assert position_in_bbox(point, bounds) is expected


def test_cursor_cannot_cross_snapshot_comparator_or_process():
    pages = Pages(10)
    scope = ("operation", "snapshot-a", "comparator-a")
    rows = [{"id": "a"}, {"id": "b"}]

    def page(store, scope, cursor=None):
        return store.page(rows, key=lambda row: (row["id"],), scope=scope, limit=1, cursor=cursor)

    cursor = page(pages, scope)["next_cursor"]
    assert page(pages, scope, cursor) == {"items": rows[1:], "next_cursor": None}
    for store, other in (
        (Pages(10), scope),
        (pages, ("operation", "snapshot-b", "comparator-a")),
        (pages, ("operation", "snapshot-a", "comparator-b")),
    ):
        with pytest.raises(ProblemError) as exc:
            page(store, other, cursor)
        assert exc.value.code == "INVALID_CURSOR"


def test_local_registry_denies_unregistered_references():
    with pytest.raises(Unresolvable):
        get_contract().accepts({"$ref": "https://unregistered.invalid/schema.json"}, {})


def test_pattern_preserves_search_and_prefix_matching():
    contract = get_contract()
    assert contract.accepts({"pattern": "dataset"}, "a dataset label")
    location = {"pattern": "^/api/v1/runs/run:"}
    assert contract.accepts(location, "/api/v1/runs/run:some-id")
    assert not contract.accepts(location, "/other/api/v1/runs/run:some-id")
    assert not contract.accepts({"pattern": r"^\d+$"}, "１２")


def test_repository_reads_are_detached():
    repository = FixtureRepository()
    dataset_id = "dataset:synthetic-006"
    snapshot = repository.dataset(dataset_id)
    snapshot.detail["item"]["data_origin"] = "other"
    snapshot.observations[0]["position"][0] = 123
    assert repository.dataset(dataset_id).detail["item"]["data_origin"] == "SYNTHETIC"
    assert repository.dataset(dataset_id).observations[0]["position"] == [0, 0]
