from django.test import SimpleTestCase

from tickets.phone_fields import clean_text, normalize_phone


class PhoneFieldTests(SimpleTestCase):
    def test_sentinels_are_empty(self):
        self.assertEqual(clean_text("undefined"), "")
        self.assertEqual(clean_text(" NaN "), "")
        self.assertEqual(clean_text(None), "")

    def test_letters_are_rejected(self):
        self.assertIsNone(normalize_phone("тест"))
        self.assertIsNone(normalize_phone("undefined"))
        self.assertIsNone(normalize_phone("12345"))

    def test_russian_numbers_are_normalized(self):
        self.assertEqual(normalize_phone("+7 (906) 059-01-10"), "79060590110")
        self.assertEqual(normalize_phone("89060590110"), "79060590110")
        self.assertEqual(normalize_phone("9060590110"), "79060590110")
