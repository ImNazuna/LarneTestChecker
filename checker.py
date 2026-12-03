"""Monitor the NI DVA booking site for Larne Test Centre appointments."""

import html
import json
import logging
import re
import smtplib
import ssl
import subprocess
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from urllib.parse import urljoin, urlparse

from app_paths import CONFIG_PATH, LOG_DIR

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError as error:
    raise RuntimeError(
        "Missing dependencies. Install them with: "
        "python3 -m pip install -r requirements.txt"
    ) from error

# Setup logging
LOG_DIR.mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / "checker.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

_NO_AVAILABILITY_RE = re.compile(
    r"\b(?:no\s+(?:\w+\s+){0,3}(?:available|availability|slots?|appointments?)"
    r"|not\s+(?:\w+\s+){0,2}available|unavailable|fully\s+booked)\b",
    re.IGNORECASE,
)
_AVAILABILITY_RE = re.compile(
    r"\b(?:available\s+(?:slots?|appointments?|bookings?)"
    r"|(?:slots?|appointments?|bookings?)\s+(?:are\s+)?available)\b",
    re.IGNORECASE,
)
_DATE_RE = re.compile(
    r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}"
    r"|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}"
    r"|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})\b"
)
_TIME_RE = re.compile(r"\b(?:[01]?\d|2[0-3]):[0-5]\d(?:\s*[ap]m)?\b", re.IGNORECASE)
_BOOKING_ACTION_RE = re.compile(r"\b(?:book|reserve|select)\b", re.IGNORECASE)


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


class DVASlotChecker:
    """Checks NI DVA booking site for available driving test slots."""

    BASE_URL = "https://dva-bookings.nidirect.gov.uk"
    SEARCH_URL = f"{BASE_URL}/BookDriver/Driver/DriverSearch"
    SLOTS_URL = f"{BASE_URL}/BookDriver/Slot/SlotSearch"

    def __init__(self, config):
        self.config = config
        self.dva = config["dva_booking"]
        self.email_config = config.get("email", {"enabled": False})
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-GB,en;q=0.9",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
        })

    @staticmethod
    def _has_slot_evidence(text):
        """Ignore centre labels and no-slot messages; require availability evidence."""
        normalized = " ".join(text.split())
        if _NO_AVAILABILITY_RE.search(normalized):
            return False
        if _AVAILABILITY_RE.search(normalized):
            return True
        return bool(
            _DATE_RE.search(normalized)
            and _TIME_RE.search(normalized)
            and _BOOKING_ACTION_RE.search(normalized)
        )

    def get_verification_token(self, html):
        """Extract __RequestVerificationToken from form."""
        soup = BeautifulSoup(html, "html.parser")
        token_input = soup.find("input", {"name": "__RequestVerificationToken"})
        if token_input:
            return token_input.get("value", "")
        return ""

    def search_driver(self):
        """Step 1: Submit driver search form with licence details."""
        logger.info("Fetching driver search page...")

        try:
            # Get the form page first (for CSRF token & cookies)
            resp = self.session.get(self.SEARCH_URL, timeout=30)
            resp.raise_for_status()

            token = self.get_verification_token(resp.text)
            if not token:
                logger.error("Booking page did not contain a verification token.")
                return None

            # Submit the search form
            form_data = {
                "__RequestVerificationToken": token,
                "LicenceNumber": self.dva["licence_number"],
                "TheoryCertNumber": self.dva.get("theory_cert_number", ""),
                "DateOfBirth": self.dva.get("date_of_birth", ""),
                "TestCategory": self.dva.get("test_category", "B"),
            }

            logger.info("Submitting driver search.")

            resp = self.session.post(
                self.SEARCH_URL,
                data=form_data,
                timeout=30,
                allow_redirects=True
            )
            resp.raise_for_status()

            # Check if we got through or got an error
            if "error" in resp.text.lower() and "validation" in resp.text.lower():
                soup = BeautifulSoup(resp.text, "html.parser")
                errors = soup.find_all(class_="validation-summary-errors")
                if errors:
                    logger.error("Driver search validation failed. Check the saved details.")
                    return None

            return resp

        except requests.RequestException as e:
            logger.error(f"Request failed: {e}")
            return None

    def check_available_slots(self):
        """Step 2: Check for available slots at the configured centre."""
        logger.info("=" * 50)
        logger.info("CHECKING FOR AVAILABLE SLOTS")
        logger.info(f"Centres: {', '.join(self.dva['preferred_centres'])}")
        logger.info(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info("=" * 50)

        # First authenticate/search
        search_resp = self.search_driver()
        if search_resp is None:
            logger.warning("Driver search failed. Will retry next cycle.")
            return []

        # Look for available slots in the response
        available_slots = []

        try:
            soup = BeautifulSoup(search_resp.text, "html.parser")

            # Try to find slot/centre information on the page
            # The DVA site typically shows available centres after driver search
            # Look for common patterns in booking systems

            # A centre name on its own is not evidence that an appointment is available.
            tables = soup.find_all("table")
            for table in tables:
                rows = table.find_all("tr")
                for row in rows:
                    row_text = row.get_text(" ", strip=True)
                    for centre in self.dva["preferred_centres"]:
                        if (
                            centre.upper() in row_text.upper()
                            and self._has_slot_evidence(row_text)
                        ):
                            cells = row.find_all(["td", "th"])
                            slot_info = " | ".join(c.get_text(strip=True) for c in cells)
                            available_slots.append({
                                "centre": centre,
                                "details": slot_info,
                            })

            # A centre link may be navigational; only count explicit slot evidence.
            links = soup.find_all("a")
            for link in links:
                link_text = link.get_text(" ", strip=True)
                for centre in self.dva["preferred_centres"]:
                    if (
                        centre.upper() in link_text.upper()
                        and self._has_slot_evidence(link_text)
                    ):
                        href = link.get("href", "")
                        available_slots.append(
                            {
                                "centre": centre,
                                "details": link_text,
                                "url": urljoin(self.BASE_URL, href),
                            }
                        )

            # Check status messages and slot containers, but not centre dropdowns.
            for element in soup.find_all(["div", "span", "li"]):
                text = element.get_text(" ", strip=True)
                for centre in self.dva["preferred_centres"]:
                    if (
                        centre.upper() in text.upper()
                        and self._has_slot_evidence(text)
                    ):
                        available_slots.append({
                            "centre": centre,
                            "details": text,
                        })

            # Try navigating to slot search if we got redirected
            if "/Slot" in search_resp.url or "/slot" in search_resp.url:
                logger.info("Redirected to slot page - checking dates...")
                self._check_slot_page(soup, available_slots)

            # Try to follow to slot selection page
            if not available_slots:
                base_origin = urlparse(self.BASE_URL).netloc
                slot_links = soup.find_all("a", href=True)
                for sl in slot_links:
                    if "slot" in sl.get("href", "").lower() or "book" in sl.get("href", "").lower():
                        slot_url = urljoin(self.BASE_URL, sl["href"])
                        parsed_url = urlparse(slot_url)
                        if parsed_url.scheme != "https" or parsed_url.netloc != base_origin:
                            continue
                        try:
                            slot_resp = self.session.get(slot_url, timeout=30)
                            slot_resp.raise_for_status()
                            slot_soup = BeautifulSoup(slot_resp.text, "html.parser")
                            self._check_slot_page(slot_soup, available_slots)
                        except requests.RequestException as e:
                            logger.debug(f"Could not follow slot link: {e}")
                        if available_slots:
                            break

        except Exception as e:
            logger.error(f"Error parsing response: {e}")

        # Report findings
        if available_slots:
            # Deduplicate
            seen = set()
            unique_slots = []
            for slot in available_slots:
                key = f"{slot['centre']}_{slot.get('details', '')}"
                if key not in seen:
                    seen.add(key)
                    unique_slots.append(slot)

            logger.info(f"\n{'!' * 50}")
            logger.info(f"SLOTS FOUND: {len(unique_slots)} at Larne Test Centre!")
            logger.info(f"{'!' * 50}")
            for slot in unique_slots:
                logger.info(f"  Centre: {slot['centre']}")
                logger.info(f"  Details: {slot.get('details', 'N/A')}")
                if "url" in slot:
                    logger.info(f"  Link: {slot['url']}")
                logger.info("")

            return unique_slots
        else:
            logger.info("No slots found at Larne Test Centre this check.")
            return []

    def _check_slot_page(self, soup, available_slots):
        """Parse a slot/appointment selection page."""
        for element in soup.find_all(["tr", "a", "button", "div"]):
            text = element.get_text(" ", strip=True)
            for centre in self.dva["preferred_centres"]:
                if (
                    centre.upper() in text.upper()
                    and self._has_slot_evidence(text)
                ):
                    available_slots.append({
                        "centre": centre,
                        "details": text[:200],
                    })

    def send_email_alert(self, slots):
        """Send email notification about available slots."""
        if not self.email_config.get("enabled"):
            logger.info("Email alerts disabled in config.")
            return

        try:
            subject = "Larne Test Checker: possible appointment availability"
            booking_url = html.escape(str(self.dva.get("url", "")), quote=True)

            body = f"""
<html>
<body style="font-family: Arial, sans-serif; background: #f4f4f4; padding: 20px;">
<div style="max-width: 600px; margin: 0 auto; background: white; border-radius: 12px; padding: 30px; box-shadow: 0 2px 10px rgba(0,0,0,0.1);">
    <h1 style="color: #2d7d46; margin-top: 0;">Driving Test Slot Found!</h1>
    <p style="color: #333; font-size: 16px;">Possible appointments detected at Larne Test Centre:</p>

    <table style="width: 100%; border-collapse: collapse; margin: 20px 0;">
        <tr style="background: #2d7d46; color: white;">
            <th style="padding: 12px; text-align: left;">Centre</th>
            <th style="padding: 12px; text-align: left;">Details</th>
        </tr>
"""
            for i, slot in enumerate(slots):
                bg = "#f9f9f9" if i % 2 == 0 else "#ffffff"
                centre = html.escape(str(slot.get("centre", "Larne")), quote=True)
                details = html.escape(str(slot.get("details", "Available")), quote=True)
                body += f"""
        <tr style="background: {bg};">
            <td style="padding: 12px; font-weight: bold;">{centre}</td>
            <td style="padding: 12px;">{details}</td>
        </tr>
"""

            body += f"""
    </table>

    <div style="background: #fff3cd; border: 1px solid #ffc107; border-radius: 8px; padding: 16px; margin: 20px 0;">
        <strong>Act fast!</strong> Book immediately before the slot is taken.
    </div>

    <a href="{booking_url}" style="display: inline-block; background: #2d7d46; color: white; padding: 14px 28px; text-decoration: none; border-radius: 8px; font-weight: bold; font-size: 16px;">
        Check the booking site
    </a>

    <p style="color: #666; font-size: 12px; margin-top: 30px;">
        Checked at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}<br>
        Larne Test Checker
    </p>
</div>
</body>
</html>
"""

            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = self.email_config["sender_email"]
            msg["To"] = self.email_config["recipient_email"]
            msg.attach(MIMEText(body, "html"))

            with smtplib.SMTP(
                self.email_config["smtp_server"],
                self.email_config["smtp_port"],
                timeout=30
            ) as server:
                server.starttls(context=ssl.create_default_context())
                server.login(self.email_config["sender_email"], self.email_config["sender_password"])
                server.send_message(msg)

            logger.info(f"Email alert sent to {self.email_config['recipient_email']}")

        except Exception as e:
            logger.error(f"Failed to send email: {e}")

    def send_desktop_alert(self, slots):
        """Send macOS desktop notification."""
        if not self.config.get("notifications", {}).get("desktop_alert"):
            return

        title = "Possible appointment availability"
        message = "A possible slot was detected at Larne. Check the app."

        try:
            subprocess.run([
                "osascript", "-e",
                f'display notification "{message}" with title "{title}" sound name "Glass"'
            ], check=False)
            logger.info("Desktop notification sent.")
        except Exception as e:
            logger.debug(f"Desktop notification failed: {e}")

    def run_check(self):
        """Run a single check cycle."""
        slots = self.check_available_slots()

        if slots:
            self.send_email_alert(slots)
            self.send_desktop_alert(slots)
            return True
        return False


def is_within_schedule(config):
    """Check if current time is within the configured schedule."""
    schedule = config["schedule"]
    now = datetime.now()

    day_name = now.strftime("%A").lower()
    if day_name not in schedule["days"]:
        return False

    hour = now.hour
    if hour < schedule["start_hour"] or hour >= schedule["end_hour"]:
        return False

    return True


def run():
    """Main entry point - run a single check."""
    config = load_config()
    checker = DVASlotChecker(config)
    found = checker.run_check()
    return found


if __name__ == "__main__":
    run()
