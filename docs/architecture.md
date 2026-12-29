# Architecture

![Pipeline flow: the Digitraffic API feeds five Databricks notebooks (fetch, Bronze, Silver, quality gate, Gold), a dashboard and a Genie Agent. If a quality check fails, the run stops and sends an email. Train IC 45 on 15 December is followed through every step.](images/architecture.png)

## The flow, step by step
1. **Fetch** (`00_fetch`): downloads one day of trains from the Digitraffic API and saves them unchanged as JSON Lines.
2. **Bronze** (`01_bronze`): loads every train into a table, plus load time and source file.
3. **Silver** (`02_silver`): turns each train into one row per stop, and keeps only trains in scope.
4. **Quality gate** (`03_quality`): runs 5 checks. If one fails, the run stops, Gold is not built, and the job emails me.
5. **Gold** (`04_gold`): works out delays and on-time rate per train, route and station.
6. **Dashboard**: reads the Gold tables.
7. **Genie Agent**: answers questions in plain English by writing SQL on the Gold tables.

## Schedule
| Job | Time (Helsinki) | Loads | Why |
|---|---|---|---|
| `fmi_daily` | 06:00 | yesterday | Fresh results every morning |
| `fmi_lookback` | 07:00 | the day before yesterday | Some arrival times reach the API after 06:00 |

## Tables
| Layer | Table | One row = | Write mode |
|---|---|---|---|
| Bronze | bronze_trains | one train per day (raw) | replaceWhere |
| Silver | silver_stop_events | one stop event (arrival or departure) of one train | MERGE |
| Quality | dq_results | one check per run | append |
| Gold | gold_train_legs | one train's trip per day | replaceWhere |
| Gold | gold_route_daily | one route per day | replaceWhere |
| Gold | gold_station_daily | one station per day | replaceWhere |

`replaceWhere` and `MERGE` make reruns safe: loading a day again replaces it instead of adding duplicates. `dq_results` is a log, so it grows with every run.

## Scope
Long-distance trains stopping at 2+ of Helsinki (HKI), Tampere (TPE), Turku (TKU).
Bronze keeps all trains; filtering happens in Silver.

## Code
| Where | What |
|---|---|
| `notebooks/` | Read tables, call shared logic, write with replaceWhere/MERGE, check results |
| `src/fmi/dates.py` | `resolve_run_date`, `run_date_from_widgets`: which day a run processes |
| `src/fmi/silver.py` | `SILVER_KEY`, `build_stop_events`: raw trains into one row per stop event, `keep_scope_trains`: trains stopping at 2+ scope stations |
| `src/fmi/quality.py` | `run_checks`: the 5 quality checks, failed-row count per check |
| `src/fmi/gold.py` | `STATIONS`, `ON_TIME_MIN`, `build_legs`, `build_routes`, `build_stations` |
| `src/fmi/table_docs.py` | `parse_dictionary`, `comment_sql`: data dictionary into Unity Catalog descriptions |
| `genie/genie_agent.json` | Genie Agent setup: instructions, example SQL and benchmark questions |
| `resources/*.job.yml` | Definitions of `fmi_daily` and `fmi_lookback`, exported from Databricks as a record (no `databricks.yml`, so not deployed from here) |
| `tests/` | pytest on `src/fmi`; Spark tests use a local Spark and hand-made rows |
| `.github/workflows/tests.yml` | Runs `pytest` on every push and pull request |
