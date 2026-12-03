# NI DVA Driving Test Slot Checker

Automated system that monitors the NI DVA booking website for available driving test slots at **Larne** test centre only. Sends slot alerts by email and/or WhatsApp, with WhatsApp status messages when no slots are found.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                        GITHUB ACTIONS                             │
│                                                                   │
│   ┌─────────────┐     ┌──────────────┐     ┌────────────────┐   │
│   │  Cron        │────▶│  checker.py  │────▶│  DVA Booking   │   │
│   │  Schedule    │     │              │     │  Website       │   │
│   │  (every 5m)  │     │  - Submits   │     │  (nidirect)    │   │
│   └─────────────┘     │    licence   │     └───────┬────────┘   │
│                        │  - Parses    │             │             │
│                        │    response  │◀────────────┘             │
│                        └──────┬───────┘                           │
│                               │                                   │
│                    ┌──────────┴──────────┐                       │
│                    │                     │                        │
│              SLOTS FOUND            NO SLOTS                     │
│                    │                     │                        │
│                    ▼                     ▼                        │
│   ┌─────────────────────┐  ┌─────────────────────┐              │
│   │  Email / WhatsApp   │  │  WhatsApp Status    │              │
│   │  "SLOT FOUND!       │  │  "NO SLOTS          │              │
│   │   Book NOW!"        │  │   Next check 5min"  │              │
│   └─────────┬───────────┘  └─────────┬───────────┘              │
└─────────────┼─────────────────────────┼──────────────────────────┘
              │                         │
              ▼                         ▼
┌──────────────────────────────────────────────────────────────────┐
│              SMTP Email / Optional Twilio API                     │
│                  Email and WhatsApp                              │
└──────────────────────┬───────────────────────────────────────────┘
                       │
                       ▼
              ┌─────────────────┐
              │  YOUR PHONE     │
              │  (Email /       │
              │   WhatsApp)     │
              │                 │
              │  You book       │
              │  manually on    │
              │  DVA website    │
              └─────────────────┘
```

---

## How It Works

```
1. GitHub Actions fires every 5 minutes (Mon-Sat, 06-16 UTC)
         │
         ▼
2. checker.py loads your credentials from GitHub Secrets
         │
         ▼
3. Connects to DVA booking site with your licence number
         │
         ▼
4. Searches for available slots at LARNE only
         │
         ├── FOUND ──▶ Configured email and/or WhatsApp alert + link
         │
         └── NONE ───▶ WhatsApp: "NO SLOTS. Next check in 5 min."
```

---

## Setup Instructions

### Step 1: Clone the repo

```bash
git clone https://github.com/ImNazuna/LarneTestChecker.git
cd LarneTestChecker
```

### Step 2: Add your DVA credentials

Open [Actions secrets and variables](https://github.com/ImNazuna/LarneTestChecker/settings/secrets/actions) and add these **repository secrets**:

| Secret | What it is |
|--------|------------|
| `DVA_LICENCE_NUMBER` | Your NI driving licence number |
| `DVA_DOB` | Your date of birth in `DD/MM/YYYY` format |
| `DVA_THEORY_CERT` | Your theory test certificate number |

Keep these credentials private. Do not paste them into source files, issues, or chat messages.

### Step 3: Choose how to receive alerts

Set repository **variables** on the same settings page. Variables are switches/settings; passwords and tokens belong in secrets.

| Variable | Value | Default |
|----------|-------|---------|
| `WHATSAPP_ENABLED` | `true` or `false` | `true` |
| `EMAIL_ENABLED` | `true` or `false` | `false` |
| `EMAIL_SMTP_SERVER` | SMTP server, e.g. `smtp.gmail.com` or `smtp.office365.com` | `smtp.gmail.com` |
| `EMAIL_SMTP_PORT` | SMTP port | `587` |

At least one notification method must be enabled.

**For WhatsApp**, leave `WHATSAPP_ENABLED` unset or set it to `true`. Add these repository secrets:

| Secret | What it is |
|--------|------------|
| `TWILIO_ACCOUNT_SID` | Twilio Account SID |
| `TWILIO_AUTH_TOKEN` | Twilio Auth Token |
| `WHATSAPP_TO_NUMBER` | Your phone number with country code, such as `+1...` |

In Twilio, configure the WhatsApp sandbox and join it from your phone. The sandbox sender is `whatsapp:+14155238886`.

**For email**, set `EMAIL_ENABLED` to `true` and add:

| Secret | What it is |
|--------|------------|
| `EMAIL_SENDER_EMAIL` | Email address used to sign in to SMTP |
| `EMAIL_RECIPIENT_EMAIL` | Address that receives slot alerts |
| `EMAIL_SENDER_PASSWORD` | SMTP password or provider app password |

For Gmail, use `smtp.gmail.com`, port `587`, and a Google app password (not your regular account password). For Microsoft 365, use `smtp.office365.com`, port `587`, and credentials permitted for SMTP AUTH by your organization. If you want email instead of WhatsApp, set `WHATSAPP_ENABLED` to `false`. Email alerts are sent when a slot is found; the periodic “NO SLOTS” status is currently WhatsApp-only.

### Step 4: Run and monitor the workflow

The scheduled workflow checks Larne every 5 minutes, Monday to Saturday, during its configured hours. GitHub may delay scheduled starts. To run it manually:

1. Open the [Actions page](https://github.com/ImNazuna/LarneTestChecker/actions).
2. Select **DVA Slot Checker**.
3. Choose **Run workflow**, then confirm.
4. Open the completed run to read logs and check for alert delivery.

The workflow must be enabled and present on the repository's default branch. The checker only finds possible availability; book any slot yourself on the DVA website.

### Step 5: Navigate the code

| File | Purpose |
|------|---------|
| `README.md` | Setup and usage guide |
| `.github/workflows/check_slots.yml` | Schedule, secrets, and notification configuration for GitHub Actions |
| `checker.py` | Searches the booking response and sends alerts |
| `scheduler.py` | Runs checks locally using the same checker |
| `gui.py` | macOS desktop interface for editing settings and running checks |
| `config.example.json` | Safe starter configuration for local use |

---

## Schedule

| Setting | Value |
|---------|-------|
| **Frequency** | Every 5 minutes |
| **Days** | Monday to Saturday |
| **UTC window** | 06:00-16:55 UTC, Monday-Saturday |
| **Cron (UTC)** | `*/5 6-16 * * 1-6` |

GitHub Actions cron uses UTC and does not adjust for daylight saving time. This window is 07:00-17:55 during UK summer time and 06:00-16:55 during UK winter time.

DVA releases Category B appointments **3 months ahead** on the **first working day of each month**. Cancellations appear randomly.

---

## Notifications

### When slots ARE found:
```
🚗 DVA DRIVING TEST SLOT FOUND!

Centres: LARNE
  - LARNE: Available

⚡ Book NOW before it's taken!
🔗 https://dva-bookings.nidirect.gov.uk/BookDriver/Driver/DriverSearch

Checked: 09:25:00
```

### When NO slots available:
```
DVA Check: NO SLOTS
Centres: LARNE
Checked: 2026-07-07 09:25
Next check in 5 min.
```

---

## File Structure

```
LarneTestChecker/
├── .github/
│   └── workflows/
│       └── check_slots.yml   ← GitHub Actions cron job
├── gui.py                    ← macOS settings and monitoring window
├── Start LarneTestChecker.command ← Finder launcher for the GUI
├── checker.py                ← Core: DVA scraping + email/WhatsApp alerts
├── scheduler.py              ← Local runner (alternative to GitHub Actions)
├── config.example.json       ← Safe starter config with placeholder credentials
├── config.json               ← Local config (git-ignored, not needed for GH Actions)
├── .gitignore
└── README.md                 ← This file
```

---

## Running Locally (Optional)

### Use the macOS GUI

```bash
# Create an isolated Python environment and install dependencies once
python3 -m venv .venv
source .venv/bin/activate
python -m pip install requests beautifulsoup4

# Create your private local config from the example
cp config.example.json config.json

# Launch the desktop window
python gui.py
```

The Mac GUI requires Python with Tk/Tcl support (check with `python3 -m tkinter`). You can also double-click `Start LarneTestChecker.command` in Finder; it uses `.venv` if available. In the GUI, use the **Booking**, **Schedule**, and **Alerts** tabs; then **Save settings**, **Check now**, or **Start monitoring**. The app writes `config.json` with owner-only file permissions. Its settings are local: changing GitHub Actions secrets or schedule still requires changing repository settings/workflow.

The GUI checks for Larne only. The example config disables notifications and contains placeholders; enable at least one alert method and fill in its credentials before running. `config.json` is ignored by Git. Email notifications are sent for found slots, while no-slot status messages are WhatsApp-only.

### Use the command line

To run one check, use `python3 checker.py`. To repeat checks using the local schedule in `config.json`, use `python3 scheduler.py`.

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| Workflow fails while creating config | Check the DVA secrets and the credentials required by each enabled notification method; variable switches must be `true` or `false` |
| No WhatsApp received | Set `WHATSAPP_ENABLED` to `true` and ensure you joined the Twilio sandbox |
| No email received | Set `EMAIL_ENABLED` to `true`; check SMTP server/port, sender credentials, spam folder, and provider SMTP access |
| "Access forbidden" from DVA | Site may be down or licence number incorrect |
| Missed checks | GitHub Actions may delay scheduled runs under load |

---

## Important Notes

- This tool **monitors only**. You must **book the slot manually** when alerted.
- DVA website is only accessible during certain hours.
- The checker runs every 5 minutes; avoid running multiple copies at once to limit requests to the DVA service.
- Twilio free trial gives you enough credits for months of notifications.
- The Twilio WhatsApp sandbox requires re-joining every 72 hours of inactivity.
- Email is sent only when a possible slot is detected; the periodic no-slots status remains WhatsApp-only.

---

## Tech Stack

- **Python 3.12** — requests + BeautifulSoup
- **GitHub Actions** — free cron scheduling
- **Twilio** — optional WhatsApp message delivery
- **SMTP** — optional email delivery
- **DVA nidirect** — NI driving test booking system
