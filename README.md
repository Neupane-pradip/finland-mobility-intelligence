# Finland Mobility Intelligence

[![tests](https://github.com/Neupane-pradip/finland-mobility-intelligence/actions/workflows/tests.yml/badge.svg)](https://github.com/Neupane-pradip/finland-mobility-intelligence/actions/workflows/tests.yml)

How punctual are Finland's long-distance trains between Helsinki, Tampere and Turku?
A daily Databricks pipeline fetches every train from the open Digitraffic API, cleans and checks the data, and publishes punctuality metrics to a dashboard every morning at 06:00.

Scope (v1): long-distance trains stopping at 2+ of Helsinki (HKI), Tampere (TPE), Turku (TKU). On time = under 5 min late at arrival.

## Results (28 Nov - 28 Dec 2026, 31 days)
- **Overall:** 3,276 trains, 2.5 min late on average, 86.1% on time, worst 164 min (PYO 274, Tampere-Helsinki, 27 Dec).
- **Most punctual route:** Helsinki-Turku (HKI-TKU) 97.0% on time, 1.0 min average delay.
- **Least punctual:** the Helsinki-Tampere line, both ways: HKI-TPE 78.7% and TPE-HKI 83.2% on time, 3.8 and 2.7 min average delay. It is also the busiest line: 2,005 of the 3,276 trains (61%).
- **Worst station for departures:** Tampere (TPE), 13.4% of departures 5+ min late; Helsinki (HKI) 4.7%, Turku (TKU) 3.4%.

![FMI Train Punctuality dashboard](docs/images/dashboard.png)

## How it works
![Pipeline architecture](docs/images/architecture.png)

- **Daily Job** `fmi_daily` runs the 5 notebooks in order at 06:00 Helsinki time; a failure emails the owner.
- **Late data lookback:** some arrival times reach the API after 06:00 (found with Delta time travel: 4 trains on 21 Dec had no arrival time at 06:00, all on time by the afternoon). A second job, `fmi_lookback`, reloads the day before yesterday at 07:00, so every day is corrected once its data is complete. Both job definitions are saved in [`resources/`](resources) as a record of the live jobs; there is no `databricks.yml`, so they are not deployed from this repo.
- **Safe reruns:** every layer replaces one day (`replaceWhere`, `MERGE`), so rerunning a day never duplicates rows. Checked by rerunning a loaded day: row counts unchanged in all 5 tables.
- **Quality gate:** 5 checks on Silver are logged to `dq_results`; if any fails, Gold is not built.
- **Tested logic:** the Silver, quality and Gold rules live in `src/fmi/` and are unit-tested with Spark; the notebooks import the same code.

**Stack:** Databricks Free Edition (serverless), PySpark, Delta Lake, Unity Catalog, Databricks Jobs, AI/BI dashboard, Genie Agent, pytest, GitHub Actions.

## Notebooks
Run in order, each for one `run_date` (empty widget = yesterday, Helsinki time).

| Notebook | Does |
|---|---|
| `00_setup` | Creates schema `workspace.fmi` and the raw volume (once) |
| `00_fetch` | Saves one day of trains from the API to the volume |
| `01_bronze` | Loads the raw file into `bronze_trains` |
| `02_silver` | One row per stop event into `silver_stop_events` (MERGE) |
| `03_quality` | 5 checks on Silver, logged to `dq_results`; stops on failure |
| `04_gold` | Builds `gold_train_legs`, `gold_route_daily`, `gold_station_daily` |
| `05_backfill` | Runs `00_fetch`..`04_gold` for a range of days (default 15 ending yesterday), checks a rerun keeps row counts, answers Q1-Q3 for the range |
| `06_table_docs` | Writes the table and column descriptions from `docs/data_dictionary.md` into Unity Catalog, after checking they match the tables (run after a schema change) |

## Tests
Shared logic lives in `src/fmi/` and the notebooks import it, so the daily Job runs the same code the tests check.

| Module | Tested rules |
|---|---|
| `dates.py` | empty widget = yesterday, spaces ignored, invalid dates fail |
| `silver.py` | only trains stopping at 2+ scope stations are kept; passing through a station doesn't count |
| `quality.py` | each of the 5 checks catches only its own bad rows; null delay (no actual time yet) passes; an empty day fails |
| `gold.py` | 5-min on-time rule, no actual arrival = no delay, on-time % and late % only count trains that really arrived or left |
| `table_docs.py` | the data dictionary is read into table and column descriptions, notes after a table are kept, quotes are escaped in SQL |

The Spark tests run a local Spark on a few hand-made rows. GitHub Actions runs `pytest` on every push and pull request (Python 3.13, Java 17), and `main` only accepts changes that pass.

Run locally (needs Java 17+):
```
pip install -r requirements.txt
pytest
```

## Dashboard
AI/BI dashboard `FMI Train Punctuality` ([source](FMI%20Train%20Punctuality.lvdash.json)), reading the Gold tables: a KPI row with four counters (trains incl. cancelled, shown as the exact count; on-time % of arrived trains; average delay in minutes; latest day loaded), on-time % and average arrival delay by route, on-time % per day per route, late departures % by station, worst 20 arrivals.
Route and station % are computed from summed counts, never by averaging daily %, so busy days weigh more.

## Genie Agent
Genie Agent `FMI Train Punctuality Q&A` ([setup](genie/genie_agent.json)) answers punctuality questions in plain English by writing SQL on the Gold tables, for example "Which route was most punctual?".

![Genie answer: Helsinki-Turku was the most punctual route, 96.9% on time, with a bar chart of all six routes](docs/images/genie_answer.png)

This answer covers 28 Nov - 27 Dec, 6 days more than the Results above, so its percentages differ slightly.

- **Benchmark (25 Dec 2026):** 9 of 9 correct in Agent mode, where a judge scores Genie's whole answer. A later run with strict SQL result matching marked 1 correct, 6 for manual review and 2 wrong; there, rounding, different columns or using another Gold table can count as a mismatch even when the numbers agree.
- **Bug found while testing:** Genie averaged the daily averages and said Helsinki-Turku trains were 1.2 min late; the correct figure was 0.95. A new rule and measure fixed it, and a benchmark question now covers it.
- **Limits:** it has no delay causes, commuter trains or other cities, and is told to say so instead of guessing.

## Next steps
- **All of Finland and delay causes:** Bronze already holds every train in Finland and its delay-cause codes (98-99% of late trains carry one). Plan in the [roadmap](docs/roadmap.md#future-work-all-of-finland-and-delay-causes).

## Docs
- [Architecture](docs/architecture.md)
- [Roadmap](docs/roadmap.md)
- [Decisions](docs/decisions.md)
- [Data dictionary](docs/data_dictionary.md)
