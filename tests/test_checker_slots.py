import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

from checker import DVASlotChecker


def checker_for(html):
    checker = DVASlotChecker({
        "dva_booking": {
            "preferred_centres": ["LARNE"],
            "url": "https://dva-bookings.nidirect.gov.uk/BookDriver/Driver/DriverSearch",
        },
        "email": {"enabled": False},
    })
    checker.search_driver = lambda: SimpleNamespace(
        text=html,
        url=checker.SEARCH_URL,
    )
    return checker


class SlotParsingTests(unittest.TestCase):
    def test_centre_dropdown_is_not_reported_as_a_slot(self):
        checker = checker_for("<select><option value='LARNE'>Larne</option></select>")

        self.assertEqual(checker.check_available_slots(), [])

    def test_explicit_no_availability_message_is_not_reported(self):
        checker = checker_for("<div>No appointments are available at Larne.</div>")

        self.assertEqual(checker.check_available_slots(), [])

    def test_generic_availability_copy_is_not_reported_as_a_slot(self):
        checker = checker_for("<div>Check availability for Larne.</div>")

        self.assertEqual(checker.check_available_slots(), [])

    def test_explicit_available_appointments_are_reported(self):
        checker = checker_for("<div>Appointments are available at Larne.</div>")

        self.assertEqual(len(checker.check_available_slots()), 1)

    def test_date_time_and_booking_action_are_reported(self):
        html = """
        <table>
          <tr><td>Larne</td><td>12/12/2026</td><td>10:30</td><td><button>Book</button></td></tr>
        </table>
        """
        checker = checker_for(html)

        slots = checker.check_available_slots()

        self.assertEqual(len(slots), 1)
        self.assertEqual(slots[0]["centre"], "LARNE")
        self.assertIn("12/12/2026", slots[0]["details"])

    def test_foreign_booking_link_is_not_requested(self):
        checker = checker_for("<a href='https://example.invalid/slot'>Book</a>")
        checker.session.get = MagicMock()

        self.assertEqual(checker.check_available_slots(), [])
        checker.session.get.assert_not_called()

    def test_missing_verification_token_does_not_submit_driver_details(self):
        checker = checker_for("")
        checker.search_driver = DVASlotChecker.search_driver.__get__(checker)
        response = MagicMock()
        response.text = "<form></form>"
        checker.session.get = MagicMock(return_value=response)
        checker.session.post = MagicMock()

        self.assertIsNone(checker.search_driver())
        checker.session.post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
