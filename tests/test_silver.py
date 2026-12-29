from datetime import date, datetime, timezone

from fmi.silver import build_stop_events, keep_scope_trains

# Only the columns keep_scope_trains reads; Spark doesn't need the rest for this test.
COLUMNS = "departure_date date, train_number long, station string, train_stopping boolean"
DAY = date(2026, 12, 1)


def test_keeps_trains_stopping_at_two_scope_stations(spark):
    # Arrange: train 1 stops at HKI and TPE (in scope).
    # Train 2 stops at HKI but only passes TPE, so it links just 1 station (out).
    silver = spark.createDataFrame([
        (DAY, 1, "HKI", True),
        (DAY, 1, "PSL", True),   # non-scope stop: kept too, it belongs to an in-scope train
        (DAY, 1, "TPE", True),
        (DAY, 2, "HKI", True),
        (DAY, 2, "TPE", False),  # passing through, not a stop
    ], COLUMNS)

    # Act: filter to in-scope trains.
    kept = keep_scope_trains(silver)

    # Assert: all 3 rows of train 1 survive, nothing of train 2.
    assert sorted(r.train_number for r in kept.collect()) == [1, 1, 1]


# The raw fields build_stop_events reads, nested the way Bronze stores them.
RAW_COLUMNS = ("departureDate string, trainNumber long, trainType string, trainCategory string, "
               "cancelled boolean, timeTableRows array<struct<stationShortCode string, type string, "
               "scheduledTime string, actualTime string, differenceInMinutes long, "
               "trainStopping boolean, commercialStop boolean, cancelled boolean>>")


def test_raw_train_becomes_one_row_per_stop_event(spark):
    # Arrange: one long-distance train that left HKI 7 min late and has not reached TPE,
    # and one commuter train that must be left out. Each true/false differs from its
    # neighbour, so a mixed-up column shows.
    left_hki = ("HKI", "DEPARTURE", "2026-12-01T06:00:00.000Z", "2026-12-01T06:07:00.000Z",
                7, True, False, True)
    not_at_tpe = ("TPE", "ARRIVAL", "2026-12-01T07:30:00.000Z", None, 5, True, True, False)
    bronze = spark.createDataFrame([
        ("2026-12-01", 45, "IC", "Long-distance", False, [left_hki, not_at_tpe]),
        ("2026-12-01", 900, "HL", "Commuter", False, [left_hki]),
    ], RAW_COLUMNS)

    # Act
    rows = {r.station: r for r in build_stop_events(bronze).collect()}

    # Assert: only the long-distance train, with one row per stop event.
    assert set(rows) == {"HKI", "TPE"}
    hki, tpe = rows["HKI"], rows["TPE"]
    assert (hki.departure_date, hki.train_number, hki.train_type) == (DAY, 45, "IC")
    assert (hki.event_type, hki.delay_min) == ("DEPARTURE", 7)
    assert (hki.train_cancelled, hki.train_stopping) == (False, True)
    assert (hki.commercial_stop, hki.stop_cancelled) == (False, True)
    # Planned and actual time must not be swapped; the API text is UTC.
    assert hki.scheduled_at.astimezone(timezone.utc) == datetime(2026, 12, 1, 6, 0, tzinfo=timezone.utc)
    assert hki.actual_at.astimezone(timezone.utc) == datetime(2026, 12, 1, 6, 7, tzinfo=timezone.utc)
    # No actual time stays null, which is how Gold knows the train never arrived.
    assert tpe.actual_at is None
