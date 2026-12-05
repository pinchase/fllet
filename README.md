# Company Vehicle Operations & Performance Management System

## What it does

Fleet Operations centralises vehicle registers, personnel, movement, mileage, fuel purchases, deliveries, maintenance, service schedules, compliance documents, imports, reports, and management alerts. It calculates evidence-backed fleet metrics from recorded data while preserving missing, unavailable, and unverified values instead of silently converting them to zero.

Fuel km/L and cost/km are explicitly purchase-based proxies: they use complete mileage pairs against fuel litres purchased for the selected period and are blank when the required inputs are missing or distance is zero. Delivery value is not profit.

## Local setup

1. Create and activate a virtual environment.
2. Install dependencies: `pip install -r requirements.txt`.
3. Copy `.env.example` to `.env` and set a real `DJANGO_SECRET_KEY` outside development.
4. Run migrations: `python manage.py migrate`.
5. Create an administrator: `python manage.py createsuperuser`.
6. Create standard groups: `python manage.py setup_roles`.
7. Start the server: `python manage.py runserver`.

The default local database is `db.sqlite3`. Set `DATABASE_URL` to a PostgreSQL URL for deployment, for example `postgresql://user:password@host:5432/fleetops`.

## Roles

`python manage.py setup_roles` creates these Django groups:

- **Administrator**: full application access, including dashboards, reports, records, configuration, audit history, and administration. Use a Django superuser for the primary administrator account.
- **Data Entry Officer**: can submit operational records and imports, but cannot view record lists, dashboards, reports, import history, or edit existing records. Forms may show limited vehicle/personnel choices needed to submit linked records. This role has no Django admin permissions.

Assign staff accounts to **Data Entry Officer** in Django admin under Users. Do not grant them `is_staff` or `is_superuser`. After changing group membership, run `python manage.py setup_roles` to refresh the role groups.

Users still require a Django login. New screens never grant access to anonymous users.

## Main routes

- `/` public FleetOps homepage
- `/dashboard/` administrator dashboard
- `/vehicles/` vehicle register
- `/vehicles/schedules/` service schedules
- `/vehicles/compliance/` compliance documents
- `/personnel/` personnel register
- `/mileage/`, `/fuel/`, `/deliveries/`, `/maintenance/` operational entry
- `/reports/` filtered reports and CSV/XLSX export
- `/imports/` validated spreadsheet import and history
- `/upcoming/` upcoming and overdue service/compliance items
- `/admin/` Django administration and audit records

## Alerts and thresholds

Due and anomaly alerts are persisted in `OperationalAlert` with a unique fingerprint, so repeated dashboard loads do not create duplicate alerts. Service/compliance items use the configured due window in days and kilometres. Fuel anomalies use tank capacity and the configured rolling-average deviation percentage. Existing return-rate and maintenance-duration alerts also use configuration values.

Administrators change these values in Django admin under **System configuration**:

- due window: 30 days and 1,000 km by default;
- fuel anomaly deviation: 25% by default;
- rolling average: 3 prior valid fuel intervals by default;
- high return proportion: 20% by default;
- maintenance-duration review threshold: 7 days by default.

## Import format

CSV and XLSX imports are validated as an all-or-nothing batch. Invalid rows are displayed in import history and no partial batch is written. Download templates from `/imports/` or use `docs/sample_import.xlsx`.

Required columns:

- vehicles: `registration_number`, `vehicle_type`, `work_type`;
- personnel: `full_name`, `operational_role`;
- fuel: `refuelling_date`, `registration_number`, `fuel_quantity_litres`, `amount_paid`;
- deliveries: `delivery_date`, `registration_number`, `number_of_deliveries`, `number_of_returns`, `total_quantity_delivered`, `total_delivery_value`.

Optional columns accepted by the corresponding import include `remarks`, `staff_identifier`, `contact_information`, `odometer_reading`, and `shops_delivered`.

## Supported versions and configuration

- Python 3.12–3.14.
- Django 5.2–6.x, as constrained by `requirements.txt`.
- PostgreSQL 14 or newer; SQLite remains the default for non-Docker local development.
- `DATABASE_URL`, `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, and `TIME_ZONE` are read from the environment. Docker additionally uses `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD`.

## Docker

Copy `.env.example` to `.env`, set a non-placeholder secret and database password, then run:

```text
docker compose up --build
```

The web container waits for PostgreSQL, runs migrations and role setup, collects static files, and starts Gunicorn on port 8000. Create the first administrator with `docker compose exec web python manage.py createsuperuser`.

## Project structure

- `fleetops/`: settings, URL routing, WSGI/ASGI, and permission helpers.
- `vehicles/`, `personnel/`: master registers, service schedules, compliance, and assignment history.
- `mileage/`, `fuel/`, `deliveries/`, `maintenance/`: operational records and validations.
- `dashboard/`: date filtering, aggregation, upcoming/overdue items, and alerts.
- `reports/`: filtered report queries and CSV/XLSX exports.
- `imports/`: templates, validation, atomic imports, and history.
- `audit/`: audit log, system configuration, and persistent operational alerts.
- `templates/`, `static/`: server-rendered Bootstrap UI and print styling.

## Verification

Run `python manage.py makemigrations --check`, `python manage.py check`, and `python manage.py test`. Run `ruff check .` after installing requirements. The tests cover duplicate prevention, mileage completeness and calculation, service due logic, compliance validation, alert deduplication, fuel price and efficiency calculations, anomaly detection, delivery validation, maintenance duration, dashboard aggregation, permissions, audit snapshots, and atomic imports.

## Production checklist

- Use PostgreSQL and a secret `DJANGO_SECRET_KEY`.
- Set `DJANGO_DEBUG=False` and a complete `DJANGO_ALLOWED_HOSTS` list.
- Run `collectstatic` and serve `staticfiles/` from the web server.
- Configure HTTPS, database backups, media storage, and log collection.
- Review Django groups and grant only the permissions needed by each staff member.
- Configure a production object/media store if compliance documents are uploaded outside the Docker volume.
