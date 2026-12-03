import json
import stat
import tempfile
import unittest
from pathlib import Path

from gui import save_config_file, validate_config

EXAMPLE_CONFIG = Path(__file__).resolve().parents[1] / "config.example.json"


def valid_email_config():
    config = json.loads(EXAMPLE_CONFIG.read_text(encoding="utf-8"))
    config["dva_booking"].update({
        "licence_number": "12345678",
        "theory_cert_number": "TC123456",
        "date_of_birth": "01/01/1990",
    })
    config["email"].update({
        "enabled": True,
        "sender_email": "sender@example.com",
        "recipient_email": "recipient@example.com",
        "sender_password": "placeholder",
    })
    return config


class GuiConfigTests(unittest.TestCase):
    def test_accepts_email_only_larne_configuration(self):
        validate_config(valid_email_config())

    def test_rejects_check_intervals_below_five_minutes(self):
        config = valid_email_config()
        config["schedule"]["check_interval_minutes"] = 4
        with self.assertRaisesRegex(ValueError, "at least 5 minutes"):
            validate_config(config)

    def test_rejects_disabling_all_alert_methods(self):
        config = valid_email_config()
        config["email"]["enabled"] = False
        with self.assertRaisesRegex(ValueError, "Enable at least one alert method"):
            validate_config(config)

    def test_rejects_other_test_centres(self):
        config = valid_email_config()
        config["dva_booking"]["preferred_centres"] = ["Belfast"]
        with self.assertRaisesRegex(ValueError, "Larne Test Centre only"):
            validate_config(config)

    def test_saves_config_with_owner_only_permissions(self):
        config = valid_email_config()
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "config.json"
            save_config_file(config, path)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), config)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)


if __name__ == "__main__":
    unittest.main()
