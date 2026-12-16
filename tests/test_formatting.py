"""Tests for the small display-formatting helpers."""

from __future__ import annotations

import unittest
from datetime import date, time

from taxi.formatting import (
    format_booking_slot,
    format_date,
    format_date_long,
    format_slot,
    format_time,
    shorten,
)
from taxi.models import Booking


class DateAndTimeFormattingTests(unittest.TestCase):
    def test_format_date(self) -> None:
        self.assertEqual(format_date(date(2026, 12, 9)), "09 Dec 2026")

    def test_format_date_long_includes_weekday(self) -> None:
        self.assertEqual(
            format_date_long(date(2026, 12, 9)), "Wed 09 Dec 2026"
        )

    def test_format_time_is_24_hour(self) -> None:
        self.assertEqual(format_time(time(9, 5)), "09:05")

    def test_format_slot(self) -> None:
        self.assertEqual(
            format_slot(date(2026, 12, 9), time(9, 30)),
            "Wed 09 Dec 2026 at 09:30",
        )

    def test_format_booking_slot(self) -> None:
        booking = Booking(
            booking_id="B0001",
            customer_id="C0001",
            pickup="Bedford",
            dropoff="Luton",
            date=date(2026, 12, 9),
            time=time(9, 30),
        )
        self.assertEqual(format_booking_slot(booking), "Wed 09 Dec 2026 at 09:30")


class ShortenTests(unittest.TestCase):
    def test_collapses_whitespace(self) -> None:
        self.assertEqual(shorten("  Bedford   Station "), "Bedford Station")

    def test_keeps_short_text_unchanged(self) -> None:
        self.assertEqual(shorten("Luton Airport", limit=40), "Luton Airport")

    def test_truncates_long_text_with_ellipsis(self) -> None:
        result = shorten("A very long location name that will not fit", limit=20)
        self.assertLessEqual(len(result), 20)
        self.assertTrue(result.endswith("..."))


if __name__ == "__main__":
    unittest.main()
