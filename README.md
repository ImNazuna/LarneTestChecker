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

Install Python 3.12 from the [official macOS installer](https://www.python.org/downloads/macos/). Apple's older system Python may use a deprecated Tk version; the Python.org installer includes a current Tk/Tcl. Check the installation:

```bash
python3.12 --version
python3.12 -c 'import tkinter; print("Tk", tkinter.TkVersion)'
```

Create a separate environment, install dependencies, and launch the GUI:

```bash
python3.12 -m venv .venv312
source .venv312/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
[ -f config.json ] || cp config.example.json config.json
python gui.py
```

If you already created `.venv` using an older Python, `.venv312` keeps that environment intact and uses Python 3.12 instead. You can also open `Start LarneTestChecker.command` in Finder after setup. Use the **Booking**, **Schedule**, and **Alerts** tabs, then choose **Save settings**, **Check now**, or **Start monitoring**. The GUI and its schedule are local; they do not change GitHub Actions settings.

`config.json` contains private credentials, is excluded from Git, and is saved with owner-only permissions. The example config contains placeholders and has alerts disabled.

## Project files

| File | Purpose |
| --- | --- |
| `.github/workflows/check_slots.yml` | Five-minute GitHub Actions schedule and email setup |
| `checker.py` | DVA search and email/desktop notifications |
| `gui.py` | macOS settings and monitoring interface |
| `scheduler.py` | Local command-line scheduler |
| `config.example.json` | Starter local configuration |
| `requirements.txt` | Pinned runtime Python dependencies |
| `requirements-build.txt` | Runtime and pinned macOS packaging dependencies |
| `tests/` | Configuration and notification tests |

## App download and website

The matching website is in `website/`. Its GitHub Pages workflow is manual until the payment and licence setup is ready. To preview it online, enable **Settings → Pages → Build and deployment → GitHub Actions**, then run **Deploy website** from Actions. Checkout is intentionally disabled until payment and licence activation are configured.

To build a downloadable macOS `.dmg`, run **Build macOS app** from the Actions tab. Pushing a version tag such as `v1.0.0` also builds the app and attaches it to a GitHub Release. The app stores configuration and logs under the current user's Application Support folder rather than inside the installed app bundle.

Builds are not code-signed or notarized yet. macOS may warn when opening a downloaded build; distributing without that warning requires an Apple Developer ID and signing/notarization credentials. The app's local UI is separate from billing: Stripe checkout, licence enforcement, and admin accounts still need to be configured before plans are sold.

## Schedule and security

The GitHub schedule uses UTC and does not adjust for UK daylight saving time. The configured window is 07:00–17:55 UK time in summer and 06:00–16:55 in winter. Avoid running multiple local copies to limit requests to the DVA service.

The workflow requests read-only repository access. Email uses verified TLS, and the workflow creates its temporary credential file with owner-only permissions. Review [Actions secrets](https://github.com/ImNazuna/LarneTestChecker/settings/secrets/actions) periodically and remove credentials you no longer use.

Run the tests with:

```bash
python3 -m unittest discover -s tests
```
