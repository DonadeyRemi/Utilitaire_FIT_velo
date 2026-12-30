import pytest
from fit_factory import binary_fit

from fitvelo.metrics import RideSettings
from fitvelo.storage import (
    delete_ride,
    get_fit_data,
    get_ride_samples,
    list_rides,
    store_fit,
)


def test_store_fit_persists_deduplicates_and_deletes(tmp_path):
    database = tmp_path / "rides.db"
    content = binary_fit()

    first = store_fit(database, "ride.fit", content, RideSettings())
    second = store_fit(database, "same-ride.fit", content, RideSettings())

    assert first.created
    assert not second.created
    assert first.ride.id == second.ride.id
    assert first.ride.ride_date == "2025-01-01"
    assert first.ride.metrics["distance_m"] == 10
    assert len(list_rides(database)) == 1
    assert get_fit_data(database, first.ride.id) == content

    samples = get_ride_samples(database, first.ride.id)
    assert len(samples) == 2
    assert samples["speed_m_s"].tolist() == [10.0, 10.0]
    assert samples["elapsed_s"].tolist() == [0.0, 1.0]

    assert delete_ride(database, first.ride.id)
    assert list_rides(database) == []
    assert get_fit_data(database, first.ride.id) is None


def test_invalid_fit_is_not_stored(tmp_path):
    database = tmp_path / "rides.db"

    with pytest.raises(ValueError):
        store_fit(database, "bad.fit", b"not a fit", RideSettings())

    assert list_rides(database) == []
