from datetime import date, datetime

from fmi.quality import run_checks

# The key columns plus delay_min: everything run_checks reads.
COLUMNS = ("departure_date date, train_number long, station string, "
           "event_type string, scheduled_at timestamp, delay_min long")
DAY = date(2026, 12, 1)


# Helper: one stop event; the hour makes each row's key different.
def row(hour, event="ARRIVAL", delay=0):
    return (DAY, 1, "HKI", event, datetime(2026, 12, 1, hour), delay)


def test_each_check_counts_only_its_own_bad_rows(spark):
    # Arrange: one clean row, its exact duplicate, one wild delay,
    # one 11-hour delay (allowed), one unknown event type, one null delay (allowed), and one null key column.
    day = spark.createDataFrame([
        row(8),
        row(8),                 # duplicate key
        row(9, delay=1441),     # over 24 hours late: data error
        row(13, delay=660),     # 11 hours late in a storm: real, must pass
        row(10, event="STOP"),  # not ARRIVAL or DEPARTURE
        row(11, delay=None),    # no actual time yet: must pass
        # Null key column: MERGE couldn't match it on rerun. It must not
        # also count as a bad event type, since null isn't "not ARRIVAL".
        row(12, event=None),
    ], COLUMNS)

    # Act: run all 5 checks.
    checks = run_checks(day)

    # Assert: each bad row trips exactly its own check, nothing else.
    assert checks == {
        "rows_exist": 0,
        "key_unique": 1,
        "key_not_null": 1,
        "event_type_valid": 1,
        "delay_reasonable": 1,
    }


def test_empty_day_fails_rows_exist(spark):
    # Arrange: no rows at all, like a day where fetch never ran.
    day = spark.createDataFrame([], COLUMNS)

    # Act + Assert: the gate must stop on an empty day.
    assert run_checks(day)["rows_exist"] == 1