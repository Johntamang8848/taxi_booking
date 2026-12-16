"""Tests for password hashing and verification."""

from __future__ import annotations

import unittest

from taxi.security import ALGORITHM, hash_password, verify_password


class PasswordHashingTests(unittest.TestCase):
    def test_hash_uses_documented_format(self) -> None:
        stored = hash_password("Password1", iterations=1_000)
        algorithm, iterations, salt, digest = stored.split("$")
        self.assertEqual(algorithm, ALGORITHM)
        self.assertEqual(iterations, "1000")
        self.assertEqual(len(salt), 32)
        self.assertEqual(len(digest), 64)

    def test_hash_never_contains_the_password(self) -> None:
        self.assertNotIn("Password1", hash_password("Password1", iterations=1_000))

    def test_correct_password_verifies(self) -> None:
        stored = hash_password("Password1", iterations=1_000)
        self.assertTrue(verify_password("Password1", stored))

    def test_wrong_password_fails(self) -> None:
        stored = hash_password("Password1", iterations=1_000)
        self.assertFalse(verify_password("Password2", stored))

    def test_hash_is_salted(self) -> None:
        first = hash_password("Password1", iterations=1_000)
        second = hash_password("Password1", iterations=1_000)
        self.assertNotEqual(first, second)
        self.assertTrue(verify_password("Password1", first))
        self.assertTrue(verify_password("Password1", second))

    def test_empty_password_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            hash_password("")
        with self.assertRaises(ValueError):
            hash_password(None)  # type: ignore[arg-type]

    def test_non_positive_iterations_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            hash_password("Password1", iterations=0)

    def test_malformed_hashes_return_false(self) -> None:
        for stored in (
            "",
            "not-a-hash",
            "pbkdf2_sha256$1000$nothex$nothex",
            "md5$1000$00$00",
            "pbkdf2_sha256$0$00$00",
            None,
        ):
            with self.subTest(stored=stored):
                self.assertFalse(verify_password("Password1", stored))  # type: ignore[arg-type]

    def test_non_string_password_returns_false(self) -> None:
        stored = hash_password("Password1", iterations=1_000)
        self.assertFalse(verify_password(None, stored))  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
