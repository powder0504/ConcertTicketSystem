# Concert Ticket Booking System

DSC5003 · Track 1: Database Application Development · Group 10

This Flask application uses **MySQL 8.0 with InnoDB** to manage concert listings, seat reservations, orders, and financial transactions. Customers can search and save shows, select seats, and simulate payments and refunds. Administrators can publish and unlist shows, update titles, and review inventory and transaction records.

MySQL row locks serialize reservations for the same seat. A unique index on a generated column enforces one active order per seat. Triggers record payment and refund events, and the revenue view aggregates them by show and transaction date.

## Run the MySQL application

Requirements are Python 3.10+ and MySQL 8.0.16+. Run these commands from the project directory.

1. Sign in to MySQL as an administrator, create the application database and account, and replace the example password.

   ```sql
   CREATE DATABASE concert_ticket CHARACTER SET utf8mb4;
   CREATE USER 'concert_app'@'localhost' IDENTIFIED BY 'replace-with-your-password';
   GRANT ALL PRIVILEGES ON concert_ticket.* TO 'concert_app'@'localhost';
   ```

2. Import the schema into a new database using a MySQL account authorized to create triggers. Adjust the executable path if needed.

   ```powershell
   & "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -h 127.0.0.1 -u root -p --default-character-set=utf8mb4 -D concert_ticket -e "source schema.sql"
   ```

3. Create the virtual environment and install dependencies. Copy the example configuration on first setup.

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   Copy-Item .env.example .env
   ```

   Set the database credentials in `.env`. Generate a session secret with `python -c "import secrets; print(secrets.token_hex(32))"` and assign it to `SECRET_KEY`.

4. Load sample shows and create an administrator. The command prompts for the administrator password.

   ```powershell
   $env:DB_ENGINE = "mysql"
   .\.venv\Scripts\python.exe -m flask --app app seed-demo
   .\.venv\Scripts\python.exe -m flask --app app create-admin group10_admin
   .\.venv\Scripts\python.exe -m flask --app app run --port 5031
   ```

   After setup, Windows users can also double-click `start-mysql.bat`. Keep the terminal open and visit [the MySQL application](http://127.0.0.1:5031/).

### Administrator sign-in

Sign in as `group10_admin` with the password chosen during setup. The previously configured local course installation uses `demo_admin` with password `Concert5003!`. The application opens the administration page after a successful administrator sign-in.

## Reproduce the concurrency experiment

Initialize a dedicated MySQL test database and set `DB_NAME` to that database. Configure credentials with access to it. Each run inserts synthetic test records.

```powershell
$env:DB_ENGINE = "mysql"
.\.venv\Scripts\python.exe test_concurrency.py --workers 10
.\.venv\Scripts\python.exe test_concurrency.py --workers 25
.\.venv\Scripts\python.exe test_concurrency.py --workers 50
```

Each group competes for one seat. The expected result is one successful reservation. The script also checks expiry, refunds, rebooking, permissions, ledger totals, and index use. See the [course report](Group10-English-report.pdf) for the measured results and limitations.

For the 5–8 minute course recording, demonstrate seat selection, simulated payment and refund, administrative inventory and ledger views, and the MySQL concurrency test.

## Supplementary SQLite demonstration

On Windows, double-click `start-sqlite.bat` and open [the local demonstration](http://127.0.0.1:5030/). The first launch installs Python dependencies and initializes `concert-demo.sqlite3`. The local demonstration administrator is `demo_admin` with password `Concert5003!`. DB Browser for SQLite can display the saved orders and transactions.

## Project files

| File | Purpose |
| --- | --- |
| `app.py`, `templates/site.html` | Flask routes and user interface |
| `ticketing.py`, `db.py` | Ticketing operations and database transactions |
| `schema.sql`, `schema_sqlite.sql` | MySQL schema and supplementary SQLite schema |
| `start-mysql.bat`, `start-sqlite.bat`, `local_demo.py` | Local launch commands |
| `test_concurrency.py` | Concurrency and integration checks |
| `build_report.py` | Report source. Install ReportLab and run `python build_report.py --output Group10-English-report.pdf` to regenerate it. |

Complete the team majors, contributions, and recording link before submission. The source is available in the [project repository](https://github.com/powder0504/ConcertTicketSystem).
