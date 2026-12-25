# Data

This folder holds small seed and sample data only, such as demo airports, aircraft, flights, and seats used for development and demonstrations. All data is synthetic. No real customer or payment data is stored in the repository.

| File | Purpose |
|---|---|
| `airports_and_aircraft.json` | Demo airports and aircraft, added with `python -m src.load_sample_data`. |
| `airline_schedules.json` | Flights of the simulated Airline Flight Data System, used by the import (FR-15). Dates are stored as days from today. The last two flights are invalid on purpose, to show how the import rejects them. |
