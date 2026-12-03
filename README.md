# Larne Test Checker

Checks the NI DVA booking site for possible driving test appointments at **Larne Test Centre only**. It can run every five minutes in GitHub Actions and send email alerts, or run locally with the macOS GUI.

The checker only reports possible availability. You must book a test yourself on the [DVA website](https://dva-bookings.nidirect.gov.uk/BookDriver/Driver/DriverSearch).

## GitHub Actions setup

1. Add these repository **secrets** under [Settings → Secrets and variables → Actions](https://github.com/ImNazuna/LarneTestChecker/settings/secrets/actions):

   | Secret | Value |
   | --- | --- |
   | `DVA_LICENCE_NUMBER` | Your NI driving licence number |
   | `DVA_DOB` | Date of birth (`DD/MM/YYYY`) |
   | `DVA_THEORY_CERT` | Theory test certificate number |
   | `EMAIL_SENDER_EMAIL` | SMTP sign-in email address |
   | `EMAIL_RECIPIENT_EMAIL` | Address to receive slot alerts |
   | `EMAIL_SENDER_PASSWORD` | SMTP password or provider app password |

2. Under **Variables**, set `EMAIL_ENABLED` to `true`. Optionally set `EMAIL_SMTP_SERVER` and `EMAIL_SMTP_PORT`; defaults are `smtp.gmail.com` and `587`.
3. Open [Actions](https://github.com/ImNazuna/LarneTestChecker/actions), select **DVA Slot Checker**, and choose **Run workflow** to test it. The scheduled workflow runs every five minutes, Monday–Saturday, 06:00–16:55 UTC. GitHub may delay scheduled runs.
4. Check the workflow run logs for the result. Email is sent only when a possible slot is detected; no-slot checks are logged without sending email.

For Gmail, use an app password. Microsoft 365 requires SMTP AUTH to be allowed for the account. Never put booking or email credentials in source files, commits, issues, or logs. If you used an older version with Twilio, remove its unused repository secrets and rotate the old Twilio Auth Token.

## Run on macOS

With Python 3.10 or later (including Tk/Tcl support), install dependencies and launch the GUI:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp config.example.json config.json
python gui.py
```

You can also open `Start LarneTestChecker.command` in Finder. Use the **Booking**, **Schedule**, and **Alerts** tabs, then choose **Save settings**, **Check now**, or **Start monitoring**. The GUI and its schedule are local; they do not change GitHub Actions settings. The GUI needs Python with Tk/Tcl support.

`config.json` contains private credentials, is excluded from Git, and is saved with owner-only permissions. The example config contains placeholders and has alerts disabled.

## Project files

| File | Purpose |
| --- | --- |
| `.github/workflows/check_slots.yml` | Five-minute GitHub Actions schedule and email setup |
| `checker.py` | DVA search and email/desktop notifications |
| `gui.py` | macOS settings and monitoring interface |
| `scheduler.py` | Local command-line scheduler |
| `config.example.json` | Starter local configuration |
| `requirements.txt` | Pinned Python dependencies |
| `tests/` | Configuration and notification tests |

## Schedule and security

The GitHub schedule uses UTC and does not adjust for UK daylight saving time. The configured window is 07:00–17:55 UK time in summer and 06:00–16:55 in winter. Avoid running multiple local copies to limit requests to the DVA service.

The workflow requests read-only repository access. Email uses verified TLS, and the workflow creates its temporary credential file with owner-only permissions. Review [Actions secrets](https://github.com/ImNazuna/LarneTestChecker/settings/secrets/actions) periodically and remove credentials you no longer use.

Run the tests with:

```bash
python3 -m unittest discover -s tests
```
