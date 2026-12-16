"""Application-wide configuration values."""

from __future__ import annotations

from pathlib import Path

APP_NAME = "CityCab"
APP_TAGLINE = "Taxi Booking System"
APP_VERSION = "1.0.0"

# Paths -------------------------------------------------------------------
PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = PACKAGE_DIR.parent
DEFAULT_DATA_DIR = PROJECT_DIR / "data"

CUSTOMERS_FILENAME = "customers.csv"
DRIVERS_FILENAME = "drivers.csv"
ADMINS_FILENAME = "admins.csv"
BOOKINGS_FILENAME = "bookings.csv"

# Business rules ----------------------------------------------------------
# The brief only asks for a pickup date and time, not a duration.  A trip is
# therefore reserved for this many minutes when checking a driver's schedule.
TRIP_DURATION_MINUTES = 60

# Input formats -----------------------------------------------------------
DATE_FORMAT = "%Y-%m-%d"
TIME_FORMAT = "%H:%M"
DATE_INPUT_HINT = "YYYY-MM-DD"
TIME_INPUT_HINT = "HH:MM (24-hour)"

# Seed accounts -----------------------------------------------------------
DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_PASSWORD = "Admin@123"
DEFAULT_DRIVER_USERNAME = "driver1"
DEFAULT_DRIVER_PASSWORD = "Driver@123"

DEMO_CUSTOMER_EMAIL = "jane@example.com"
DEMO_CUSTOMER_PASSWORD = "Customer@123"
