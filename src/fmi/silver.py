from pyspark.sql import DataFrame
from pyspark.sql import functions as F

# Same station list Gold uses: one copy, so Silver and Gold can't disagree.
from fmi.gold import STATIONS

# One Silver row = one stop event; MERGE matches on these, quality checks them.
SILVER_KEY = ["departure_date", "train_number", "station", "event_type", "scheduled_at"]

TRAIN = ["departure_date", "train_number"]


def build_stop_events(bronze: DataFrame) -> DataFrame:
    """One row per stop event of each long-distance train, with flat, typed columns."""
    return (
        bronze
        # Commuter and cargo trains are out of v1 scope; Bronze still keeps them.
        .where(F.col("trainCategory") == "Long-distance")
        # Each element of timeTableRows becomes a row.
        .select("*", F.explode("timeTableRows").alias("row"))
        .select(
            F.col("departureDate").cast("date").alias("departure_date"),
            F.col("trainNumber").alias("train_number"),
            F.col("trainType").alias("train_type"),
            F.col("cancelled").alias("train_cancelled"),
            F.col("row.stationShortCode").alias("station"),
            F.col("row.type").alias("event_type"),
            # API text ends in Z (UTC); cast turns it into a real timestamp, still UTC.
            F.col("row.scheduledTime").cast("timestamp").alias("scheduled_at"),
            F.col("row.actualTime").cast("timestamp").alias("actual_at"),
            F.col("row.differenceInMinutes").alias("delay_min"),
            # Keep passing points too; Gold decides which rows count as real stops.
            F.col("row.trainStopping").alias("train_stopping"),
            F.col("row.commercialStop").alias("commercial_stop"),
            F.col("row.cancelled").alias("stop_cancelled"),
        )
    )


def keep_scope_trains(silver: DataFrame) -> DataFrame:
    """Keep all stop events of trains that really stop at 2+ scope stations."""
    in_scope = (
        silver
        # Real stops only: passing through a station doesn't link it.
        .where(F.col("station").isin(STATIONS) & F.col("train_stopping"))
        .groupBy(*TRAIN)
        .agg(F.countDistinct("station").alias("scope_stations"))
        .where(F.col("scope_stations") >= 2)
    )
    # left_semi: keep silver rows whose train is in in_scope; adds no columns.
    return silver.join(in_scope, TRAIN, "left_semi")
