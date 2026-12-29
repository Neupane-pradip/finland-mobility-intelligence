# Finland Mobility Intelligence

[![tests](https://github.com/Neupane-pradip/finland-mobility-intelligence/actions/workflows/tests.yml/badge.svg)](https://github.com/Neupane-pradip/finland-mobility-intelligence/actions/workflows/tests.yml)

How punctual are long-distance trains between Helsinki, Tampere and Turku?

Every morning at 06:00, this project downloads yesterday's trains from the open Digitraffic API, cleans and checks the data in Databricks, and updates a dashboard.

It covers long-distance trains that stop in at least two of the three cities: Helsinki (HKI), Tampere (TPE) and Turku (TKU). A train is on time if it arrives less than 5 minutes late.

## Results (28 Nov - 28 Dec 2026, 31 days)
- **All trains:** 3,276 trains. Of those that arrived, 86.1% were on time, and the average delay was 2.5 min.
- **Best route:** Helsinki to Turku, 97.0% on time, 1.0 min average delay.
- **Worst route:** Helsinki to Tampere, 78.7% on time, 3.8 min average delay. The other direction was next: 83.2% and 2.7 min. This is also the busiest line, with 2,005 trains in both directions (61%).
- **Late departures (5+ min):** Tampere 13.4%, Helsinki 4.7%, Turku 3.4%.
- **Longest delay:** 164 min, night train PYO 274 from Tampere to Helsinki on 27 Dec.

![FMI Train Punctuality dashboard](docs/images/dashboard.png)

## How it works
![Pipeline architecture](docs/images/architecture.png)

- **Daily job:** `fmi_daily` runs 5 notebooks in order at 06:00 Helsinki time. If one fails, I get an email.
- **Late data:** some arrival times reach the API after 06:00. A second job, `fmi_lookback`, runs at 07:00 and loads the day before yesterday again to fill them in.
- **Quality checks:** 5 checks run on the cleaned data. If one fails, the job stops and the results are not updated.
- **Safe to rerun:** loading a day again replaces it, so no train is counted twice. I tested this by reloading a day: the row counts in all 5 tables stayed the same.

The settings of both jobs are saved in [`resources/`](resources) for reference. They are not deployed from this repo.

**Stack:** Databricks Free Edition (serverless), PySpark, Delta Lake, Unity Catalog, Databricks Jobs, AI/BI dashboard, Genie Agent, pytest, GitHub Actions.

## Notebooks
`00_fetch` to `04_gold` each process one day. If no date is given, they use yesterday.

| Notebook | Does |
|---|---|
| `00_setup` | Creates the schema and the folder for raw files (run once) |
| `00_fetch` | Downloads one day of trains from the API |
| `01_bronze` | Loads the raw file into `bronze_trains` |
| `02_silver` | Makes one clean row per arrival or departure in `silver_stop_events` |
| `03_quality` | Runs 5 checks, saves the results in `dq_results`, and stops if one fails |
| `04_gold` | Builds `gold_train_legs`, `gold_route_daily` and `gold_station_daily` |
| `05_backfill` | Loads many days in one go (15 by default) |
| `06_table_docs` | Copies the descriptions in `docs/data_dictionary.md` to the Databricks tables |

## Tests
The main rules are in `src/fmi/`. The notebooks import them, so the daily job runs the same code that is tested.

| File | What is tested |
|---|---|
| `dates.py` | No date means yesterday; a wrong date gives an error |
| `silver.py` | Raw fields go into the right columns; only trains that stop in at least two of the cities are kept |
| `quality.py` | Each check finds its own kind of bad row; a day with no data fails |
| `gold.py` | The 5-minute rule; trains that never arrived don't count in the on-time % |
| `table_docs.py` | Table and column descriptions are read correctly |

GitHub Actions runs the tests on every push and pull request. Only changes that pass can be merged into `main`.

To run them yourself (needs Java 17+):
```
pip install -r requirements.txt
pytest
```

## Dashboard
The dashboard `FMI Train Punctuality` ([source](FMI%20Train%20Punctuality.lvdash.json)) shows:
- number of trains, on-time %, average delay and the latest day loaded
- on-time % and average delay for each route
- on-time % per day between Helsinki and Tampere
- late departures for each station
- the 20 most delayed arrivals

Percentages over several days are calculated from the number of trains, not by averaging the daily percentages. This way busy days count more.

## Genie Agent
You can also ask questions in plain English, for example "Which route was most punctual?". The Genie Agent `FMI Train Punctuality Q&A` ([setup](genie/genie_agent.json)) writes the SQL and answers from the Gold tables.

![Genie answer: Helsinki-Turku was the most punctual route, 96.9% on time, with a bar chart of all six routes](docs/images/genie_answer.png)

This answer covers 28 Nov - 27 Dec, one day less than the results above, so the numbers can differ a little.

- **Test:** I asked it 9 questions with known answers (25 Dec 2026). In Agent mode, where a judge scores the whole answer, all 9 were correct. A stricter run that compares SQL results marked 1 correct, 6 to review by hand and 2 wrong. That mode can mark an answer wrong for having extra columns or using another table, even when the numbers agree.
- **Mistake found and fixed:** it said Helsinki-Turku trains were 1.2 min late on average. The correct number was 0.95. It had averaged the daily averages, so I added a rule and a test question for this.
- **Limits:** it knows nothing about delay causes, commuter trains or other cities, and is told to say so instead of guessing.

## Next steps
Add all of Finland and the reasons for delays. The raw data already has every train in Finland and codes for the delay causes. See the [roadmap](docs/roadmap.md#future-work-all-of-finland-and-delay-causes).

## Data source
Source: [Fintraffic / digitraffic.fi](https://www.digitraffic.fi/en/), license [CC 4.0 BY](https://creativecommons.org/licenses/by/4.0/). This project filters and summarises the data.

## Docs
- [Architecture](docs/architecture.md)
- [Roadmap](docs/roadmap.md)
- [Decisions](docs/decisions.md)
- [Data dictionary](docs/data_dictionary.md)
