# Source Code

This folder contains the application source code. The code is produced and maintained through the Agentic AI workflow described in `docs/ai_development_log.md`, and each module is linked to its requirements in `docs/traceability_matrix.md`.

Planned modules (see `docs/incremental_development_plan.md`):

| Module | Increment | Responsibility |
|---|---|---|
| `auth` | v0.1.0 (implemented) | Registration, login/logout, password hashing, roles, administrator accounts |
| `flights` | v0.2.0 (implemented) | Flight, airport, and aircraft administration, seat creation, and the airline data import |
| `search` | v0.3.0 (implemented) | Flight search, filtering, and sorting |
| `booking` | v0.4.0 | Seat availability, pending bookings, and 10-minute seat holds |
| `payment` | v0.5.0 | Simulated payment, booking confirmation, and e-tickets |
| `bookings_mgmt`, `notifications` | v0.6.0 | My Bookings, cancellation, refunds, and confirmation notifications |

Shared files: `main.py` starts the application, `database.py` holds the SQLite schema, `setup_manager.py` creates the System Manager account, `load_sample_data.py` adds the demo airports and aircraft, and `web/` holds the pages.

## Run the application

Python 3.10 or newer is required. Run these commands from the repository root:

```
pip install -r requirements.txt
python -m src.setup_manager
python -m src.load_sample_data
uvicorn --factory src.main:create_app
```

`python -m src.setup_manager` is needed once and asks for the name, email, and password of the System Manager. `python -m src.load_sample_data` is optional. It adds the airports and aircraft that the sample airline flights use. Then open http://127.0.0.1:8000.

To manage flights, log in as the System Manager, create an administrator account, and log in with that account.

To search for flights, sign up as a customer and log in.

| Environment variable | Purpose |
|---|---|
| `FLIGHT_DB` | Path of the database file. The default is `flight_booking.db` in the repository root. |
| `AIRLINE_DATA` | Path of the simulated airline data. The default is `data/airline_schedules.json`. |
| `SECURE_COOKIES` | Set to `1` when the application is served over HTTPS. |
