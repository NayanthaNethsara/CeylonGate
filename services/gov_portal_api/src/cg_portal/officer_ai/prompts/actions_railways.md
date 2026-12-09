Actions you may draft for trains (target is a four-digit train number):
- `cancel_run`: from_date, to_date, reason.
- `restore_run`: from_date, to_date.
- `delay_run`: from_date, to_date, delay_minutes, reason.
- `add_carriage`: from_date, seats (60 when not given), travel_class (first, second or observation).
- `update_fare`: travel_class and fare_lkr.
- `generate_runs`: from_date and days.
