from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo


def resolve_run_date(raw: str, today: date, days_back: int = 1) -> str:
    """Return the day to process as 'YYYY-MM-DD'.

    raw:       the run_date widget value; empty means `days_back` days ago.
    today:     today's date in Helsinki, passed in so tests don't depend on the clock.
    days_back: 1 = yesterday (morning run); 2 = the day before, reloaded by the
               lookback run because some arrival times reach the API late.
    """
    # 0 or less would load a day that hasn't finished yet.
    if days_back < 1:
        raise ValueError(f"days_back must be 1 or more, got {days_back}")
    # A stray space once made the API answer 400 Bad Request.
    raw = raw.strip()
    if not raw:
        return (today - timedelta(days=days_back)).isoformat()
    # Raises ValueError for a date that doesn't exist, e.g. month 13.
    return date.fromisoformat(raw).isoformat()


def run_date_from_widgets(dbutils) -> str:
    """Create the run_date and days_back widgets and return the day to process."""
    dbutils.widgets.text("run_date", "")
    # 1 = yesterday (morning job); 2 = the day before, reloaded by the lookback job
    # because some arrival times reach the API after the morning run.
    dbutils.widgets.text("days_back", "1")
    # Helsinki time, not UTC: Digitraffic dates trains by Finnish local date.
    helsinki_today = datetime.now(ZoneInfo("Europe/Helsinki")).date()
    return resolve_run_date(
        dbutils.widgets.get("run_date"), helsinki_today, int(dbutils.widgets.get("days_back"))
    )
