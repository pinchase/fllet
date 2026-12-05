# Fleet Operations architecture

This project is a server-rendered Django application for recording company vehicle operations and turning those records into management information.

## Runtime architecture

- `fleetops/` contains settings, URL routing, WSGI/ASGI entry points, and shared permission helpers.
- `vehicles/` and `personnel/` provide the operational master registers.
- `mileage/`, `fuel/`, `deliveries/`, and `maintenance/` contain the transaction models, validation rules, forms, and entry screens.
- `dashboard/` contains period selection, aggregation services, and transparent rule-based alerts.
- `reports/` contains filtered report queries and CSV/XLSX export.
- `imports/` validates CSV/XLSX batches atomically and keeps import history.
- `audit/` records who created or corrected important records and stores before/after snapshots.

The application uses Django templates and Bootstrap. No client-side framework or Node build step is required. PostgreSQL is the production database; SQLite is the default local database so a new developer can run the test suite immediately.

## Important data rules

- Vehicle, vehicle/date/session mileage, and vehicle/date delivery uniqueness is enforced at the database layer.
- Vehicle and staff records are never deleted through normal screens. Transaction records use protected foreign keys so history cannot disappear accidentally.
- Mileage distance is calculated only when both morning and evening readings are recorded. Unavailable, pending, and missing readings are distinct states.
- Fuel is reported as purchased litres and expenditure. Fuel consumption and fuel efficiency are not inferred without the required full-tank or equivalent evidence.
- Delivery value is labelled delivery value, not revenue or profit.
- Open maintenance records represent vehicles currently at a garage and update vehicle status to `Under maintenance`.
- Driver assignment changes create dated `VehicleAssignment` history records.

## Roles

Run `manage.py setup_roles` after migrations. The command creates the standard Django groups: Administrator, Management, Operations Officer, Data Entry Officer, and Viewer. The application screens use these roles in addition to Django authentication.

## Future extensions

Shop-level delivery analysis should add a separate delivery-stop model rather than parsing `shops_delivered`. A future full-tank fuel method can add a fuel-consumption or tank-event model without changing purchase history.
