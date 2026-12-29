# Decisions

| Date | Decision | Reason |
|---|---|---|
| 2026-12-04 | v1 = long-distance trains on HKI-TPE-TKU | Results can be checked by hand; fits Free Edition quota |
| 2026-12-04 | Bronze keeps all trains; filter in Silver | Scope can widen without re-fetching |
| 2026-12-04 | Fetch yesterday's date, not today | A finished day has final actual times |
| 2026-12-04 | Fetch data inside Databricks (Path A) | Internet test returned 200; Free Edition can reach rata.digitraffic.fi |
| 2026-12-04 | Raw files land in volume `workspace.fmi.raw` | Free Edition offers Unity Catalog volumes, not own cloud storage |
| 2026-12-04 | Laptop is for git, docs and local tests only; fetching runs in Databricks | Follows Path A; keeps one source of truth for fetched data |
| 2026-12-05 | Default run_date = yesterday in Europe/Helsinki, not UTC | Digitraffic dates trains by Finnish local date; cluster clock is UTC |
| 2026-12-05 | Removed empty scripts/fetch_trains.py | Fetching lives in notebooks/00_fetch.ipynb (Path A) |
| 2026-12-08 | Bronze = Delta table `workspace.fmi.bronze_trains`, overwrite per run_date with replaceWhere | Reruns replace a day instead of duplicating it (tested: 1760 rows before and after rerun) |
| 2026-12-08 | Bronze keeps timeTableRows nested | Raw shape stays as the API sent it; flattening is Silver's job |
| 2026-12-08 | Bronze writes use mergeSchema | API may add new fields on some days; table grows instead of failing |
| 2026-12-08 | No partitioning on Bronze | Table is small; Databricks advises against partitions under ~1 TB |
| 2026-12-08 | Silver = one row per stop event (arrival or departure), table `workspace.fmi.silver_stop_events` | Gold metrics are per station and per trip; explode once here |
| 2026-12-08 | Silver key = departure_date, train_number, station, event_type, scheduled_at | Train number is unique only per day; scheduled_at covers a train passing a station twice |
| 2026-12-08 | Silver writes with MERGE, plus DELETE for this day's rows missing from source | Reruns update instead of duplicating (tested: 13356 rows before and after rerun); trains leaving scope get removed |
| 2026-12-08 | Scope filter: long-distance trains that really stop (train_stopping) at 2+ of HKI, TPE, TKU; keep all their stop rows | Passing through doesn't link cities; Gold needs the whole trip |
| 2026-12-08 | Silver keeps passing points (train_stopping = false) | Gold decides which rows count as stops |
| 2026-12-09 | Quality gate = notebook 03_quality; 5 checks on one run_date, raises on failure | Gold must not run on bad data; an error stops the Job |
| 2026-12-09 | dq_results is append-only (one row per check per run) | It's a log of runs; reruns and failures stay visible via checked_at |
| 2026-12-09 | delay_reasonable range = -70..600 min | Night trains run up to 35 min early (seen 8 Dec); winter delays can be hours |
| 2026-12-09 | Group by departure_date, never by date of scheduled_at | Night trains cross midnight (train 274: departure_date 8 Dec, stops 9 Dec UTC) |
| 2026-12-10 | gold_train_legs = one row per train: first scope departure to last scope arrival | Answers "how late at the last triangle station"; route and station tables build on it |
| 2026-12-10 | On time = under 5 min late at arrival | Common threshold for Finnish long-distance punctuality |
| 2026-12-10 | Cancelled or never-arrived trains stay in Gold with null delay and null on_time | They are counted, but don't skew average delay or on-time % |
| 2026-12-10 | Delay counts only when actual_at exists | A stop with no actual time didn't happen; its API difference is not a real delay |
| 2026-12-10 | gold_train_legs written with replaceWhere per departure_date | Same rerun-safe pattern as Bronze |
| 2026-12-10 | gold_train_legs accepted after a manual check of 9 Dec | 108 trains in both Silver scope and Gold; train 964 (TKU-HKI, worst of the day) shows 36 min in Gold and in the Digitraffic API |
| 2026-12-11 | gold_route_daily = one row per day and route, built from gold_train_legs | Answers "which route is most punctual"; routes are directional (HKI-TPE and TPE-HKI apart), same as legs |
| 2026-12-11 | gold_station_daily = one row per day and scope station, built from Silver departures | Answers "which station has the worst departure delays"; legs only hold arrival delay |
| 2026-12-11 | Late departure = 5+ min late | Same threshold as on-time arrival |
| 2026-12-11 | Route and station tables store counts next to percentages | Multi-day % = sum(on_time_trains) / sum(arrived); averaging daily % is wrong |
| 2026-12-11 | Route and station tables written with replaceWhere per departure_date | Same rerun-safe pattern as gold_train_legs |
| 2026-12-11 | Route and station tables accepted for 10 Dec | Cell 12 passed: 110 trains in routes = legs; station departures = Silver scope departures; cancelled, on-time and arrived totals match the day |
| 2026-12-13 | Backfill = 05_backfill runs the daily notebooks per day via dbutils.notebook.run | Reuses the tested pipeline; no second code path for old days |
| 2026-12-13 | Backfill 15 days (28 Nov - 12 Dec), oldest first, stop at first failed day | Steadier numbers than one day; ~2 min per day fits Free Edition; finished days stay loaded |
| 2026-12-13 | Rerun safety checked on one day (2026-12-05), not all 15 | Same write path for every day; row counts unchanged in all 5 tables after rerun |
| 2026-12-13 | Daily Job fmi_daily = 5 chained notebook tasks (fetch, bronze, silver, quality, gold), no parameters | Empty run_date already means yesterday (Helsinki); a failed task shows which layer broke |
| 2026-12-13 | Job runs 06:00 Europe/Helsinki, serverless; only fetch retries (2x, 5 min apart); email on failure | Trains past midnight have finished; API is sometimes slow; quality failure must stop the chain, not retry |
| 2026-12-15 | Dashboard = Databricks AI/BI (Lakeview), 4 SQL datasets on Gold, file kept in the repo | Included in Free Edition; reads Gold directly; versioned with the code |
| 2026-12-15 | Job trigger set as Advanced 06:00 Europe/Helsinki; Simple "every day" trigger removed | Simple trigger repeats at creation time (00:47), before late trains finish |
| 2026-12-16 | Shared logic in `src/fmi/`, notebooks add `../src` to `sys.path` and import it | Notebooks and CI run the same tested code; no package build needed |
| 2026-12-21 | Gold logic as DataFrame-in, DataFrame-out functions (`build_legs`, `build_routes`, `build_stations`); notebooks keep reading, writing and checks | Functions can be tested on hand-made rows without tables; `STATIONS` now one copy for Silver and Gold |
| 2026-12-21 | Spark tests on local Spark (Java 17 + `pyspark==4.3.0`), not on Databricks | CI needs no workspace token or compute; fixed rows give known answers; ~20 s Spark start paid once per run |
| 2026-12-22 | Silver scope filter and the 5 quality checks moved to `src/fmi/silver.py` and `quality.py` with tests; Silver key shared as `SILVER_KEY` | Same pattern as Gold; the gate decides whether Gold runs, so its rules need tests too |
| 2026-12-22 | 2-day lookback: `fmi_lookback` (copy of `fmi_daily`, job parameter `days_back=2`) reloads the day before yesterday at 07:00 | Delta time travel on gold_train_legs (v34 06:00 vs v35 14:46) showed 4 TPE-HKI trains of 21 Dec without arrival time at 06:00, filled in later; safe reruns make the reload harmless; 07:00 keeps it apart from the 06:00 run |
| 2026-12-22 | Reloaded all 24 days once with the backfill | Days loaded only by the 06:00 run (13-19 Dec) still had 16 non-cancelled trains without arrival time, all TPE-HKI and mostly the same trains (262-276) every day, so late data is a repeating source pattern. Reloading changed TPE-HKI on-time from 79.9% to 80.3% and overall from 84.3% to 84.4%; departures and other routes stayed the same |
| 2026-12-29 | Four fixes: Silver columns built by tested `build_stop_events`; loop-train check runs before Gold is saved; fetch stops on an empty API answer; backfill reruns a day it just loaded | Found by an AI code audit (ponytail-audit). None had changed a result; each could have failed later |
| 2026-12-29 | delay_reasonable range widened to -70..1440 min (24 hours) | One train 10+ hours late in a storm would have blocked the whole day; highest delay in 31 days was 237 min |
| 2026-12-29 | Cleanup: date widgets in one shared function, 5 unused packages and 2 old API test cells removed | Found by an AI code audit (ponytail-audit) |
