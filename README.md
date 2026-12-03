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

The matching static website is in `website/`; it has no checkout or paywall. To publish it, enable **Settings → Pages → Build and deployment → GitHub Actions** once. After that, changes to `website/` deploy automatically, or you can run **Deploy website** from Actions.

Run **Build macOS app** from the Actions tab for a preview `.dmg`; without signing secrets, this preview is unsigned. A version tag such as `v1.0.0` builds, signs, notarizes, and attaches the `.dmg` to a GitHub Release. Release builds stop with an error until all signing secrets below are configured. The app stores configuration and logs under the current user's Application Support folder rather than inside the installed app bundle.

### Configure macOS signing and notarization

Signing and notarization require an Apple Developer membership and a **Developer ID Application** certificate. Export the certificate with its private key from Keychain Access as a password-protected `.p12` file. In App Store Connect, create an API key for notarization and download its `.p8` file. Store these values under **Settings → Secrets and variables → Actions → New repository secret**; do not commit the files or paste their contents into chat:

| Secret | Value |
| --- | --- |
| `APPLE_CERTIFICATE_P12_BASE64` | Base64-encoded `.p12` certificate |
| `APPLE_CERTIFICATE_PASSWORD` | Password used to export the `.p12` |
| `APPLE_SIGNING_IDENTITY` | Full identity, e.g. `Developer ID Application: Name (TEAMID)` |
| `APPLE_API_KEY_BASE64` | Base64-encoded App Store Connect `.p8` API key |
| `APPLE_API_KEY_ID` | Key ID shown in App Store Connect |
| `APPLE_API_ISSUER_ID` | Issuer ID shown in App Store Connect |

On macOS, encode the two files for the secrets with `base64 -i FILE | tr -d '\n'` (replace `FILE` with the local path). You can find the signing identity with `security find-identity -v -p codesigning`. Once configured, push a `v*` tag to create a signed and notarized GitHub Release. Notarization must complete and its ticket be stapled to the `.dmg` before the release is published.

## Schedule and security

The GitHub schedule uses UTC and does not adjust for UK daylight saving time. The configured window is 07:00–17:55 UK time in summer and 06:00–16:55 in winter. Avoid running multiple local copies to limit requests to the DVA service.

The workflow requests read-only repository access. Email uses verified TLS, and the workflow creates its temporary credential file with owner-only permissions. Review [Actions secrets](https://github.com/ImNazuna/LarneTestChecker/settings/secrets/actions) periodically and remove credentials you no longer use.

Run the tests with:

```bash
python3 -m unittest discover -s tests
```
