from pyspark.sql import DataFrame
from pyspark.sql import functions as F

# Same key Silver's MERGE uses, so "unique" here means the MERGE can't double-match.
from fmi.silver import SILVER_KEY

# Delays outside this range (minutes) are data errors; null = no actual time, which is allowed.
# 1440 = 24 hours: a real storm delay of 10+ hours must not block the whole day.
MIN_DELAY, MAX_DELAY = -70, 1440


def run_checks(day: DataFrame) -> dict:
    """Rows breaking each rule for one day of Silver; 0 = pass."""
    total = day.count()
    return {
        # Empty day means fetch or Bronze broke upstream.
        "rows_exist": 1 if total == 0 else 0,
        # Duplicate keys would double-count delays in Gold.
        "key_unique": total - day.dropDuplicates(SILVER_KEY).count(),
        # A null in the key means MERGE can't match the row on rerun.
        "key_not_null": day.where(" OR ".join(f"{c} IS NULL" for c in SILVER_KEY)).count(),
        "event_type_valid": day.where(~F.col("event_type").isin("ARRIVAL", "DEPARTURE")).count(),
        # between() on a null gives null, and where() drops it, so null delays pass.
        "delay_reasonable": day.where(~F.col("delay_min").between(MIN_DELAY, MAX_DELAY)).count(),
    }
