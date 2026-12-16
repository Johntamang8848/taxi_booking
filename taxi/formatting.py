"""Small formatting helpers shared by the user interfaces."""

from __future__ import annotations

from datetime import date, time

from .models import Booking


def format_date(value: date) -> str:
    """Return a short, readable date such as ``12 Dec 2026``."""

    return value.strftime("%d %b %Y")


def format_date_long(value: date) -> str:
    """Return a date including the weekday, e.g. ``Sat 12 Dec 2026``."""

    return value.strftime("%a %d %b %Y")


def format_time(value: time) -> str:
    return value.strftime("%H:%M")


def format_slot(trip_date: date, trip_time: time) -> str:
    return f"{format_date_long(trip_date)} at {format_time(trip_time)}"


def format_booking_slot(booking: Booking) -> str:
    return format_slot(booking.date, booking.time)


def shorten(value: object, limit: int = 40) -> str:
    """Condense whitespace and truncate long text for table cells."""

    text = " ".join(str(value).split())
    if len(text) <= limit:
        return text
    return text[: max(1, limit - 3)].rstrip() + "..."
