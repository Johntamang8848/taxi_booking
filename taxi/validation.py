"""Reusable input validation.

Each public validator returns a normalised value or raises ValidationError.
This keeps validation logic in one place so that the console UI, the GUI and
the services all enforce exactly the same rules.
"""

from __future__ import annotations

import re
from datetime import date, datetime, time

from .errors import ValidationError

_EMAIL_RE = re.compile(
    r"^(?=.{5,254}$)(?=.{1,64}@)"
    r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+"
    r"(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*"
    r"@"
    r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+"
    r"[A-Za-z]{2,63}$"
)

_PHONE_RE = re.compile(r"^\+?[0-9(][0-9 ()\-.]{5,19}$")

DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_PATTERN = re.compile(r"^\d{1,2}:\d{2}$")


def clean_text(
    value: object,
    field_name: str,
    *,
    min_length: int = 1,
    max_length: int = 200,
) -> str:
    """Trim and collapse whitespace in a free-text field."""

    if value is None:
        raise ValidationError(f"{field_name} is required.")
    text = " ".join(str(value).split())
    if len(text) < min_length:
        raise ValidationError(
            f"{field_name} must be at least {min_length} characters."
        )
    if len(text) > max_length:
        raise ValidationError(
            f"{field_name} must be no more than {max_length} characters."
        )
    return text


def validate_name(value: object) -> str:
    return clean_text(value, "Name", min_length=2, max_length=80)


def validate_address(value: object) -> str:
    return clean_text(value, "Address", min_length=3, max_length=200)


def validate_phone(value: object) -> str:
    if value is None:
        raise ValidationError("Phone number is required.")
    text = " ".join(str(value).strip().split())
    if not _PHONE_RE.match(text):
        raise ValidationError(
            "Enter a valid phone number (digits, spaces, brackets, +, - or .)."
        )
    digits = sum(character.isdigit() for character in text)
    if not 7 <= digits <= 15:
        raise ValidationError("A phone number must contain 7 to 15 digits.")
    return text


def validate_email(value: object) -> str:
    if value is None:
        raise ValidationError("Email address is required.")
    text = str(value).strip().lower()
    if not _EMAIL_RE.match(text):
        raise ValidationError("Enter a valid email address, for example name@example.com.")
    return text


def validate_password(value: object) -> str:
    if not isinstance(value, str) or not value:
        raise ValidationError("Password is required.")
    if len(value) < 8:
        raise ValidationError("Password must be at least 8 characters long.")
    if len(value) > 128:
        raise ValidationError("Password must be no more than 128 characters long.")
    if not any(character.isalpha() for character in value):
        raise ValidationError("Password must contain at least one letter.")
    if not any(character.isdigit() for character in value):
        raise ValidationError("Password must contain at least one number.")
    return value


def validate_location(value: object, field_name: str = "Location") -> str:
    return clean_text(value, field_name, min_length=2, max_length=120)


def parse_date(value: object) -> date:
    """Parse a date supplied as ``YYYY-MM-DD``."""

    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or "").strip()
    if not DATE_PATTERN.match(text):
        raise ValidationError("Enter a valid date in YYYY-MM-DD format.")
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValidationError("Enter a valid date in YYYY-MM-DD format.") from exc


def parse_time(value: object) -> time:
    """Parse a 24-hour time supplied as ``HH:MM``."""

    if isinstance(value, datetime):
        return value.time().replace(second=0, microsecond=0)
    if isinstance(value, time):
        return value.replace(second=0, microsecond=0)
    text = str(value or "").strip()
    if not TIME_PATTERN.match(text):
        raise ValidationError("Enter a valid time in HH:MM (24-hour) format.")
    try:
        return datetime.strptime(text, "%H:%M").time()
    except ValueError as exc:
        raise ValidationError(
            "Enter a valid time in HH:MM (24-hour) format."
        ) from exc


def ensure_future(trip_date: date, trip_time: time, now: datetime) -> datetime:
    """Return the combined datetime, rejecting times that are not in future."""

    scheduled_at = datetime.combine(trip_date, trip_time)
    if scheduled_at <= now:
        raise ValidationError("The trip date and time must be in the future.")
    return scheduled_at
