"""Tests for the shared input validation rules."""

from __future__ import annotations

import unittest
from datetime import date, datetime, time

from taxi.errors import ValidationError
from taxi.validation import (
    clean_text,
    ensure_future,
    parse_date,
    parse_time,
    validate_address,
    validate_email,
    validate_location,
    validate_name,
    validate_password,
    validate_phone,
)


class CleanTextTests(unittest.TestCase):
    def test_collapses_whitespace_and_trims(self) -> None:
        self.assertEqual(clean_text("  Jane   Doe  ", "Name"), "Jane Doe")

    def test_required_value(self) -> None:
        with self.assertRaisesRegex(ValidationError, "Name is required"):
            clean_text(None, "Name")

    def test_minimum_length(self) -> None:
        with self.assertRaisesRegex(ValidationError, "at least 2"):
            clean_text("A", "Name", min_length=2)

    def test_maximum_length(self) -> None:
        with self.assertRaisesRegex(ValidationError, "no more than 5"):
            clean_text("abcdef", "Name", max_length=5)


class NameAndAddressTests(unittest.TestCase):
    def test_valid_name(self) -> None:
        self.assertEqual(validate_name("  Jane   Doe "), "Jane Doe")

    def test_name_too_short(self) -> None:
        with self.assertRaises(ValidationError):
            validate_name("J")

    def test_name_too_long(self) -> None:
        with self.assertRaises(ValidationError):
            validate_name("J" * 81)

    def test_valid_address(self) -> None:
        self.assertEqual(
            validate_address("  14 Maple Avenue,  Bedford "),
            "14 Maple Avenue, Bedford",
        )

    def test_address_too_short(self) -> None:
        with self.assertRaises(ValidationError):
            validate_address("A1")


class PhoneTests(unittest.TestCase):
    def test_accepts_common_formats(self) -> None:
        for value in (
            "07700 900401",
            "+44 7700 900401",
            "(01234) 567890",
            "01234-567-890",
            "+1.555.123.4567",
        ):
            with self.subTest(value=value):
                self.assertTrue(validate_phone(value))

    def test_rejects_letters(self) -> None:
        with self.assertRaisesRegex(ValidationError, "valid phone number"):
            validate_phone("07700 CALLME")

    def test_rejects_too_few_digits(self) -> None:
        with self.assertRaisesRegex(ValidationError, "7 to 15 digits"):
            validate_phone("123456")

    def test_rejects_too_many_digits(self) -> None:
        with self.assertRaisesRegex(ValidationError, "7 to 15 digits"):
            validate_phone("1" * 16)

    def test_required(self) -> None:
        with self.assertRaisesRegex(ValidationError, "required"):
            validate_phone(None)


class EmailTests(unittest.TestCase):
    def test_normalises_to_lower_case(self) -> None:
        self.assertEqual(
            validate_email("  Jane.Doe@Example.COM "), "jane.doe@example.com"
        )

    def test_accepts_plus_addressing(self) -> None:
        self.assertEqual(
            validate_email("jane+taxi@example.co.uk"),
            "jane+taxi@example.co.uk",
        )

    def test_rejects_missing_at_sign(self) -> None:
        with self.assertRaisesRegex(ValidationError, "valid email"):
            validate_email("jane.example.com")

    def test_rejects_missing_domain_suffix(self) -> None:
        with self.assertRaises(ValidationError):
            validate_email("jane@example")

    def test_rejects_spaces(self) -> None:
        with self.assertRaises(ValidationError):
            validate_email("jane doe@example.com")

    def test_required(self) -> None:
        with self.assertRaisesRegex(ValidationError, "required"):
            validate_email(None)


class PasswordTests(unittest.TestCase):
    def test_accepts_valid_password(self) -> None:
        self.assertEqual(validate_password("Password1"), "Password1")

    def test_requires_minimum_length(self) -> None:
        with self.assertRaisesRegex(ValidationError, "at least 8"):
            validate_password("Pass1")

    def test_requires_a_letter(self) -> None:
        with self.assertRaisesRegex(ValidationError, "at least one letter"):
            validate_password("12345678")

    def test_requires_a_number(self) -> None:
        with self.assertRaisesRegex(ValidationError, "at least one number"):
            validate_password("Password")

    def test_requires_a_string(self) -> None:
        with self.assertRaisesRegex(ValidationError, "required"):
            validate_password(None)

    def test_rejects_excessive_length(self) -> None:
        with self.assertRaisesRegex(ValidationError, "no more than 128"):
            validate_password("A1" + "x" * 127)


class LocationTests(unittest.TestCase):
    def test_valid_location_is_trimmed(self) -> None:
        self.assertEqual(
            validate_location("  Bedford Station  ", "Pickup location"),
            "Bedford Station",
        )

    def test_custom_field_name_in_error(self) -> None:
        with self.assertRaisesRegex(ValidationError, "Drop-off location"):
            validate_location(" ", "Drop-off location")


class DateAndTimeParsingTests(unittest.TestCase):
    def test_parse_date_from_string(self) -> None:
        self.assertEqual(parse_date("2026-12-24"), date(2026, 12, 24))

    def test_parse_date_from_date(self) -> None:
        value = date(2026, 12, 24)
        self.assertIs(parse_date(value), value)

    def test_parse_date_rejects_bad_format(self) -> None:
        for value in ("24/12/2026", "2026-13-01", "2026-02-30", ""):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValidationError, "YYYY-MM-DD"):
                    parse_date(value)

    def test_parse_time_from_string(self) -> None:
        self.assertEqual(parse_time("09:30"), time(9, 30))

    def test_parse_time_from_time(self) -> None:
        value = time(9, 30, 15, 123)
        self.assertEqual(parse_time(value), time(9, 30))

    def test_parse_time_rejects_bad_format(self) -> None:
        for value in ("9am", "24:00", "10:75", ""):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValidationError, "HH:MM"):
                    parse_time(value)


class FutureRuleTests(unittest.TestCase):
    def test_future_is_allowed(self) -> None:
        now = datetime(2026, 12, 8, 9, 0)
        result = ensure_future(date(2026, 12, 8), time(10, 0), now)
        self.assertEqual(result, datetime(2026, 12, 8, 10, 0))

    def test_past_is_rejected(self) -> None:
        now = datetime(2026, 12, 8, 9, 0)
        with self.assertRaisesRegex(ValidationError, "must be in the future"):
            ensure_future(date(2026, 12, 8), time(8, 59), now)

    def test_exactly_now_is_rejected(self) -> None:
        now = datetime(2026, 12, 8, 9, 0)
        with self.assertRaises(ValidationError):
            ensure_future(date(2026, 12, 8), time(9, 0), now)


if __name__ == "__main__":
    unittest.main()
