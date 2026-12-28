# Roadmap

| Step | Goal | Status |
|---|---|---|
| 0 | Repo, Git folder, schema, volume | done |
| 1 | Fetch + explore API data | done |
| 2 | Bronze table | done |
| 3 | Silver table | done |
| 4 | Data quality checks | done |
| 5 | Gold metrics | done |
| 6 | Safe reruns + 15 days of data | done |
| 7 | Daily Databricks Job | done |
| 8 | Dashboard | done |
| 9 | Tests + CI | done |
| 10 | README + portfolio | done |
| 11 | Genie Agent on the Gold tables | done |

## Business questions
1. How late does each train reach its last stop among the three cities?
2. Which route is most punctual?
3. Which station has the worst departure delays?

## Future work: all of Finland and delay causes
Explored in `bronze_trains` (28 Nov - 22 Dec 2026), which already keeps every train in Finland. Nothing needs to be fetched again.

**What the data holds**
- About 1,150 passenger trains a day: ~960 commuter (mostly Helsinki area) and ~200 long-distance, about 10x today's scope. Cargo, locomotive and shunting runs stay out.
- 443 passenger stations, stored only as short codes (OL, not Oulu).
- Delay causes as codes only (105 codes such as E2, L2). Counted per stop they look rare (4-5% of late stops), because a cause sits on some stops, not all. Counted per train, 98-99% of trains that ended 5+ min late carry at least one cause.

**Plan**
| # | Table | One row = | Why |
|---|---|---|---|
| 1 | `dim_station` | one station with its name and location | People ask about Oulu, not OL |
| 2 | `dim_cause` | one cause code with its name | Turns E2 into readable text |
| 3 | `silver_stop_events`, widened | one stop of any passenger train, plus its cause codes | The 3-city filter moves into Gold; today's Gold numbers must stay the same |
| 4 | `gold_fi_train_daily` | one passenger train per day | Punctuality for all of Finland, commuter and long-distance kept apart |
| 5 | `gold_fi_station_daily` | one station per day | Late departures in every city |
| 6 | `gold_delay_causes` | one train and cause per day | Why trains were late; a cause repeated on many stops counts once |

**Open questions:** the on-time rule for commuter trains (likely under 3 min, long-distance under 5); whether the metadata has English names for stations and causes.
