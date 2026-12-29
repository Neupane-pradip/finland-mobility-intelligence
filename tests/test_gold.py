from datetime import date, datetime, timedelta

from fmi.gold import build_legs, build_routes, build_stations

# Same columns and types as Silver, so build_legs sees what it sees in Databricks.
COLUMNS = ("departure_date date, train_number long, train_type string, "
           "train_cancelled boolean, station string, event_type string, "
           "scheduled_at timestamp, actual_at timestamp, delay_min long")
DAY = date(2026, 12, 1)


# Helper: builds one stop-event row, so each test row is one short line.
# arrived=False = no actual time, like a train that never got there.
def stop(train, station, event, hh_mm, delay, arrived=True):
    h, m = map(int, hh_mm.split(":"))
    scheduled = datetime(2026, 12, 1, h, m)
    # actual time = scheduled + delay; timedelta handles going past :59.
    actual = scheduled + timedelta(minutes=delay) if arrived else None
    return (DAY, train, "IC", False, station, event, scheduled, actual, delay)


def test_on_time_rule_edge(spark):
    # Arrange: 2 trains HKI -> TPE, one each side of the 5-minute rule.
    stops = spark.createDataFrame([
        stop(1, "HKI", "DEPARTURE", "08:00", 0),
        stop(1, "TPE", "ARRIVAL", "09:30", 5),   # exactly 5 min late -> not on time
        stop(2, "HKI", "DEPARTURE", "10:00", 0),
        stop(2, "TPE", "ARRIVAL", "11:30", 4),   # 4 min late -> on time
    ], COLUMNS)

    # Act: run the real function; collect() brings the result rows into Python.
    legs = {r.train_number: r for r in build_legs(stops).collect()}

    # Assert: route is built right, and each train lands on its side of the rule.
    assert legs[1].route == "HKI-TPE"
    assert legs[1].on_time is False
    assert legs[2].on_time is True

def test_leg_ends_at_the_last_arrival(spark):
    # Arrange: a train from the north (e.g. Oulu) stops at TPE and goes on to HKI,
    # so it has 2 arrivals in scope, with different delays.
    stops = spark.createDataFrame([
        stop(1, "TPE", "ARRIVAL", "08:00", 9),
        stop(1, "TPE", "DEPARTURE", "08:05", 7),
        stop(1, "HKI", "ARRIVAL", "09:45", 2),
    ], COLUMNS)

    # Act
    leg = build_legs(stops).first()

    # Assert: destination, time and delay all come from HKI, not from the stop at TPE.
    assert leg.route == "TPE-HKI"
    assert leg.arrived_at == datetime(2026, 12, 1, 9, 45)
    assert leg.arrival_delay_min == 2

def test_no_actual_arrival_means_no_delay(spark):
    # Arrange: the train left HKI but has no actual arrival at TPE,
    # yet the API still sent a 3-min delay for that stop.
    stops = spark.createDataFrame([
        stop(1, "HKI", "DEPARTURE", "08:00", 0),
        stop(1, "TPE", "ARRIVAL", "09:30", 3, arrived=False),
    ], COLUMNS)

    # Act: build the leg for this one train.
    leg = build_legs(stops).first()

    # Assert: no real arrival -> no delay and no on-time verdict,
    # so this train is counted but stays out of the on-time %.
    assert leg.arrival_delay_min is None
    assert leg.on_time is None

def test_route_on_time_pct_skips_trains_that_never_arrived(spark):
    # Arrange: 3 trains on HKI-TPE: one on time, one late, one that never arrived.
    stops = spark.createDataFrame([
        stop(1, "HKI", "DEPARTURE", "08:00", 0),
        stop(1, "TPE", "ARRIVAL", "09:30", 2),                 # on time
        stop(2, "HKI", "DEPARTURE", "10:00", 0),
        stop(2, "TPE", "ARRIVAL", "11:30", 10),                # late
        stop(3, "HKI", "DEPARTURE", "12:00", 0),
        stop(3, "TPE", "ARRIVAL", "13:30", 0, arrived=False),  # never arrived
    ], COLUMNS)

    # Act: legs first, then routes, the same order as 04_gold.
    route = build_routes(build_legs(stops)).first()

    # Assert: all 3 trains counted, but on-time % is 1 of the 2 that arrived,
    # not 1 of 3, so a train that never arrived doesn't drag the % down.
    assert route.trains == 3
    assert route.arrived == 2
    assert route.on_time_trains == 1
    assert route.on_time_pct == 50.0

def test_station_late_departures_use_5_min_line(spark):
    # Arrange: 3 departures from HKI: exactly 5 min late, 4 min late,
    # and one with no actual departure (never left).
    stops = spark.createDataFrame([
        stop(1, "HKI", "DEPARTURE", "08:00", 5),                # late: 5 counts as late
        stop(2, "HKI", "DEPARTURE", "10:00", 4),                # not late
        stop(3, "HKI", "DEPARTURE", "12:00", 9, arrived=False), # never left
    ], COLUMNS)

    # Act: stations are built from stops directly, not from legs.
    hki = build_stations(stops).first()

    # Assert: all 3 departures counted, but only the 2 that really left
    # go into the late %, and exactly 5 min is on the late side.
    assert hki.departures == 3
    assert hki.departed == 2
    assert hki.late_departures == 1
    assert hki.late_pct == 50.0