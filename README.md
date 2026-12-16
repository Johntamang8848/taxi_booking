# CityCab — Taxi Booking System

A complete taxi booking application for the **CIS093-1** assessment. Customers,
drivers and administrators each log in to a role-specific area. Customers book
and manage trips, administrators assign drivers without creating schedule
conflicts, and drivers see and complete their assigned journeys.

The required **text-based menu** is the main interface. A full **Tkinter GUI** is
included as the optional extra-marks feature. Everything is written in Python
using only the standard library, and all data is stored in four readable CSV
text files.

---

## Quick start

Python 3.10 or newer is required (tested with Python 3.14).

```bash
# Required text-based menu
python3 main.py

# Optional graphical interface
python3 main.py --gui

# Start with a demo customer and two example bookings
python3 main.py --demo
python3 main.py --gui --demo

# Use a different folder for the data files
python3 main.py --data-dir ./my_data

# Show the version
python3 main.py --version
```

On the first run the application creates the `data/` folder and seeds the
default administrator and driver accounts. Existing data is never overwritten.
No `pip install` step is needed.

### Default accounts

| Role | Username / email | Password |
| --- | --- | --- |
| Administrator | `admin` | `Admin@123` |
| Driver | `driver1` (also `driver2`, `driver3`) | `Driver@123` |
| Demo customer (with `--demo`) | `jane@example.com` | `Customer@123` |

Customer accounts are created from the login screen with **Create a customer
account** (GUI) or menu option **2** (console). Drivers and administrators do
not self-register; their accounts are provisioned in the data files.

---

## Features

| Brief requirement | How it is implemented |
| --- | --- |
| Customer registration with name, address, phone, email | Registration form/menu with validation and duplicate-email detection |
| Customer login | Email and password checked against the customer file |
| Book a taxi with pickup, drop-off, date and time | Validated future booking, initially `Pending` |
| View, update and cancel bookings | Customer dashboard / “My bookings” menu |
| Driver login and view assigned trips | Upcoming and completed trip lists, with trip completion |
| Administrator login | Separate administrator dashboard and menu |
| View all bookings | Filterable table / printed list across every customer |
| Assign and reassign drivers | Administrator dialog/menu; only active, free drivers are offered |
| No two overlapping bookings for one driver | Interval overlap check on every assignment and on edits to assigned trips |
| Persistent text-file storage | Four CSV files under `data/`, written atomically |
| Required text-based menu | Full role-based console interface in `taxi/console_ui.py` |
| Optional Tkinter GUI | Branded desktop interface in `taxi/gui*.py` |
| Extra quality | PBKDF2 password hashing, tests, demo data, UML documentation |

### Screenshots

| Login | Customer dashboard |
| --- | --- |
| ![Login screen](docs/screenshots/01-login.png) | ![Customer dashboard](docs/screenshots/03-customer-dashboard.png) |

| Administrator bookings | Driver schedule |
| --- | --- |
| ![Administrator bookings](docs/screenshots/05-admin-bookings.png) | ![Administrator driver schedule](docs/screenshots/06-admin-drivers.png) |

| Assign a driver | Driver dashboard |
| --- | --- |
| ![Assign driver dialog](docs/screenshots/07-assign-driver.png) | ![Driver dashboard](docs/screenshots/08-driver-dashboard.png) |

More screenshots, including registration and the booking dialog, are in
[`docs/screenshots/`](docs/screenshots/). A captured customer session in the
required text-based menu is in
[`docs/console-demo.txt`](docs/console-demo.txt).

---

## Using the text-based menu

The main menu offers:

1. Customer login
2. Register as a new customer
3. Driver login
4. Administrator login
5. Exit

### Customer journey

1. Register with a name, address, phone number, email and password.
2. Choose **Book a taxi**, enter the pickup, drop-off, date (`YYYY-MM-DD`) and
   time (`HH:MM`, 24-hour).
3. View bookings to see the reference, route, driver and status.
4. Update or cancel an upcoming booking. Completed, cancelled and past bookings
   cannot be changed.
5. A new booking starts as **Pending** until an administrator assigns a driver.

### Administrator journey

1. Log in with an administrator account.
2. View every booking, or filter by status.
3. Choose a booking and assign an available driver. The application checks the
   driver’s whole schedule first and refuses an overlapping time.
4. Reassign an assigned booking to another free driver, or unassign it to return
   it to **Pending**.
5. Inspect each driver’s schedule to see all of their non-cancelled trips.

### Driver journey

1. Log in with a driver account.
2. View assigned upcoming trips and previously completed trips.
3. Mark an assigned trip **Completed** after dropping the customer off.

### Suggested end-to-end demonstration

```bash
python3 main.py --demo
```

Then:

1. Log in as `admin` / `Admin@123`, take the pending demo booking, and assign a
   driver.
2. Log out and log in as that driver (`driver1`, `driver2` or `driver3` with
   `Driver@123`) to see the trip.
3. Log in as `jane@example.com` / `Customer@123` to see both bookings and their
   current statuses.

---

## Architecture

The application is layered so the console and GUI share exactly the same
business rules and storage code.

```
main.py                     Command-line entry point and GUI launcher
taxi/
  app.py                    Application container; wires repositories/services
  config.py                 Constants, file names, default accounts
  models.py                 Dataclasses and BookingStatus enum
  validation.py             Reusable input validation and date/time rules
  security.py               Salted PBKDF2-HMAC-SHA256 password hashing
  repositories.py           Atomic CSV persistence and ID generation
  services.py               AuthService, BookingService, AdminService
  seed.py                   First-run admin/driver accounts
  demo.py                   Optional demo customer and bookings
  formatting.py             Human-readable dates and times
  console_ui.py             Required text-based menu
  gui.py                    Tkinter application shell
  gui_widgets.py            Styles and reusable table widget
  gui_login.py              Login and registration screens
  gui_customer.py           Customer dashboard and booking dialogs
  gui_driver.py             Driver dashboard
  gui_admin.py              Administrator dashboard and assignment
tests/                      170 automated tests (unittest)
docs/                       UML diagrams, screenshots and test evidence
data/                       Created automatically; persistent CSV data
```

**Flow of a request:** presentation → service → repository → CSV, with domain
objects and validation shared throughout. The repository layer knows nothing
about the interfaces, and the interfaces never manipulate CSV files directly.

---

## Business rules and assumptions

The brief does not specify every rule, so the following assumptions are applied
consistently and are covered by tests:

- **Trip duration is 60 minutes.** The brief asks for a pickup date and time but
  not a duration. A booking therefore reserves the driver for
  `TRIP_DURATION_MINUTES = 60` minutes. Back-to-back trips are allowed: a
  09:00–10:00 trip does not conflict with one starting at 10:00.
- **Overlap rule.** Two active bookings for the same driver conflict when
  `existing_start < requested_end` **and** `requested_start < existing_end`.
  Cancelled and completed bookings do not block future slots. The booking being
  reassigned is excluded from its own conflict check.
- **Bookings must be in the future.** Past or exactly-current date/time values
  are rejected when creating or updating a booking.
- **Only active, upcoming bookings can change.** A customer can update or
  cancel a `Pending` or `Assigned` future booking. Completed/cancelled/past
  bookings are read-only.
- **Assignments are revalidated.** When a customer moves an already-assigned
  booking, the new time is checked against that driver’s schedule before saving.
- **One driver per booking.** A booking has at most one `driver_id`. An
  administrator may reassign it, but only to an active driver with a free slot.
- **Drivers only see their own trips.** A driver cannot view or complete another
  driver’s booking.
- **Drivers mark trips completed.** There is no time gate because a trip could
  finish early or late; the driver is trusted to complete it after drop-off.
- **Roles.** Customers self-register. Driver and administrator accounts are
  created by seeding or direct data administration, as the brief does not ask
  for account-management screens.
- **Passwords are never stored in plain text.** Each password uses a unique salt
  and PBKDF2-HMAC-SHA256 (120,000 iterations by default). Test fixtures use a
  deliberately cheaper iteration count.
- **Seed data is created only when the corresponding file is empty.** Restarting
  the application does not duplicate or reset accounts.

### Booking states

```
Pending ──assign──► Assigned ──complete──► Completed
   │                    │
   │                    └──unassign──► Pending
   └────────cancel──────┴──────────────► Cancelled
```

---

## Data storage

The data folder contains four UTF-8 CSV files. IDs use readable prefixes and
zero-padded counters: `C0001`, `D0001`, `A0001`, `B0001`.

| File | Purpose | Columns |
| --- | --- | --- |
| `customers.csv` | Customer accounts | `customer_id, name, address, phone, email, password_hash, created_at` |
| `drivers.csv` | Driver accounts | `driver_id, name, phone, email, username, password_hash, active, created_at` |
| `admins.csv` | Administrator accounts | `admin_id, name, phone, email, username, password_hash, created_at` |
| `bookings.csv` | Trips and assignments | `booking_id, customer_id, pickup, dropoff, date, time, driver_id, status, created_at, updated_at` |

A booking with an empty `driver_id` is unassigned. The driver assignment is
stored directly on the booking row, so there is no separate assignment file to
keep in sync.

Writes go to a temporary file in the same folder, are flushed to disk, and are
then atomically moved into place. A crash cannot leave a half-written data file.
Dates are stored as `YYYY-MM-DD`, times as `HH:MM`, and timestamps as ISO-8601.
Password hashes use the format
`pbkdf2_sha256$<iterations>$<salt-hex>$<digest-hex>`.

The files can be opened in a spreadsheet or text editor for inspection. Invalid
columns, duplicate IDs, bad dates and unknown statuses produce clear
`DataStorageError` messages instead of corrupting data silently.

---

## Testing

The project uses the standard-library `unittest` framework — no test packages
need to be installed.

```bash
python3 -m unittest discover -s tests -t . -v
```

Result at the time of writing: **170 tests passed** in under ten seconds. The
full verbose log is saved in [`docs/test-results.txt`](docs/test-results.txt).

| Test module | Coverage |
| --- | --- |
| `test_validation.py` | Names, addresses, phones, emails, passwords, dates, times, future rule |
| `test_security.py` | Hash format, salts, correct/wrong passwords, malformed hashes |
| `test_repositories.py` | CRUD, ID generation, round-trips, duplicate/invalid CSV handling, atomic persistence |
| `test_auth.py` | Registration, duplicate email, customer/driver/admin login, inactive driver, seeding |
| `test_bookings.py` | Create/view/update/cancel rules, ownership, completion, schedules, overlap boundaries |
| `test_admin.py` | Assignment, reassignment, unassignment, inactive drivers, conflict prevention, availability |
| `test_workflow.py` | Complete customer → admin → driver journey and reload from disk; idempotent demo data |
| `test_cli.py` | `--help`, `--version`, clean console start/exit, `--demo` |
| `test_formatting.py` | Display formatting helpers |

The GUI was also smoke-tested end-to-end (registration → booking → admin
assignment → driver completion → customer cancellation) with a real Tk display;
the screenshots above are captured from that running application.

---

## UML diagrams

Mermaid source for the use-case, activity and class diagrams is in
[`docs/diagrams.md`](docs/diagrams.md). It can be pasted into any Mermaid
renderer (GitHub, Mermaid Live Editor, or the VS Code Mermaid extension) for
inclusion in the assessment report.

---

## Limitations and possible extensions

- Driver and administrator accounts are provisioned rather than managed in the
  UI. An account-management screen would be a natural extension.
- The fixed 60-minute duration is a documented assumption; a real system would
  store an estimated duration or distance per trip.
- No payments, fares, live vehicle tracking or notifications, as these are
  outside the brief.
- CSV files are ideal for coursework and easy marking; a production system
  would use a transactional database and concurrent access control.
- The GUI is optional and requires Tkinter. The console interface has no such
  dependency and is the primary interface.

---
