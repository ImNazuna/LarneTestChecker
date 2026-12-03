import unittest
from unittest.mock import MagicMock, patch


import checker


def email_config():
    return {
        "dva_booking": {
            "preferred_centres": ["LARNE"],
            "url": "https://dva-bookings.nidirect.gov.uk/BookDriver/Driver/DriverSearch",
        },
        "email": {
            "enabled": True,
            "smtp_server": "smtp.example.com",
            "smtp_port": 587,
            "sender_email": "sender@example.com",
            "recipient_email": "recipient@example.com",
            "sender_password": "placeholder",
        },
    }


class CheckerNotificationTests(unittest.TestCase):
    def test_legacy_messaging_methods_are_removed(self):
        for method in ("send_sms_alert", "send_whatsapp_alert", "send_no_slots_message"):
            self.assertFalse(hasattr(checker.DVASlotChecker, method))

    def test_smtp_uses_a_verifying_tls_context(self):
        checker_instance = checker.DVASlotChecker(email_config())
        smtp = MagicMock()
        smtp.__enter__.return_value = smtp
        tls_context = object()

        with (
            patch("checker.ssl.create_default_context", return_value=tls_context),
            patch("checker.smtplib.SMTP", return_value=smtp) as smtp_factory,
        ):
            checker_instance.send_email_alert([{"centre": "LARNE", "details": "Test slot"}])

        smtp_factory.assert_called_once_with("smtp.example.com", 587, timeout=30)
        smtp.starttls.assert_called_once_with(context=tls_context)
        smtp.login.assert_called_once_with("sender@example.com", "placeholder")
        smtp.send_message.assert_called_once()

    def test_email_escapes_untrusted_slot_details(self):
        checker_instance = checker.DVASlotChecker(email_config())
        smtp = MagicMock()
        smtp.__enter__.return_value = smtp

        with patch("checker.smtplib.SMTP", return_value=smtp):
            checker_instance.send_email_alert([
                {"centre": "<script>alert(1)</script>", "details": "<img src=x onerror=alert(1)>"}
            ])

        message = smtp.send_message.call_args.args[0]
        body = message.get_payload()[0].get_payload(decode=True).decode("utf-8")
        self.assertIn("&lt;img", body)
        self.assertNotIn("<img", body)
        self.assertIn("&lt;script&gt;", body)

    def test_no_slots_returns_without_sending_a_message(self):
        checker_instance = checker.DVASlotChecker(email_config())
        checker_instance.check_available_slots = lambda: []
        self.assertFalse(checker_instance.run_check())


if __name__ == "__main__":
    unittest.main()
