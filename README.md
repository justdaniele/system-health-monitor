# System Health Monitor

A lightweight CLI tool that monitors CPU, RAM, disk usage, and system uptime in real time. Triggers configurable threshold alerts, writes them to a log file, and optionally sends email notifications via SMTP.

Built with Python and `psutil` — no web framework, no database, no external services required unless you enable email alerts.

---

## Features

- Live terminal dashboard with ASCII progress bars and colour-coded status
- Configurable alert thresholds per metric
- Optional alert log file for audit history
- Email alerts via SMTP with both plain-text and HTML bodies
- Watch mode with adjustable refresh interval
- Credentials loaded from environment variables — nothing hard-coded

## Requirements

- Python 3.10+
- `psutil`

```bash
pip install -r requirements.txt
```

## Usage

```bash
# Single snapshot
python monitor.py

# Live dashboard, refresh every 5 seconds
python monitor.py --watch

# Custom refresh interval
python monitor.py --watch --interval 10

# Write alerts to a log file
python monitor.py --watch --log alerts.log

# Send email when alerts trigger
python monitor.py --watch --email

# All options combined
python monitor.py --watch --interval 30 --log alerts.log --email
```

## Slack setup

1. Go to [api.slack.com/apps](https://api.slack.com/apps) → **Create New App** → From scratch
2. Add feature: **Incoming Webhooks** → Activate
3. Click **Add New Webhook to Workspace** → pick a channel (e.g. `#alerts`)
4. Copy the webhook URL

```bash
export SLACK_WEBHOOK_URL=https://hooks.slack.com/services/XXX/YYY/ZZZ
python monitor.py --watch --email
```

That's it — no extra dependencies, uses Python's `urllib` from stdlib.

## Email setup

Copy `.env.example` to `.env` and fill in your SMTP credentials, then export the variables before running:

```bash
cp .env.example .env
# edit .env with your values

export $(grep -v '^#' .env | xargs)
python monitor.py --watch --email
```

For Gmail, generate an **App Password** at myaccount.google.com/apppasswords (requires 2FA enabled). Use that as `SMTP_PASSWORD` instead of your regular password.

| Variable        | Description                               |
|-----------------|-------------------------------------------|
| `SMTP_HOST`     | SMTP server hostname (e.g. smtp.gmail.com)|
| `SMTP_PORT`     | Usually `587` for STARTTLS                |
| `SMTP_USER`     | Sender email address                      |
| `SMTP_PASSWORD` | Password or app password                  |
| `ALERT_TO`      | Recipient(s), comma-separated             |
| `SMTP_FROM`     | Optional display name/address             |

## Configuration

Edit the `THRESHOLDS` dictionary at the top of `monitor.py`:

```python
THRESHOLDS = {
    "cpu_percent":  85.0,
    "ram_percent":  80.0,
    "disk_percent": 90.0,
}
```

## Example output

```
──────────────────────────────────────────────────────
  System Health Monitor   2025-06-10T14:32:01
──────────────────────────────────────────────────────
  CPU      [████████░░░░░░░░░░░░░░░░░░░░░░]  27.3%
  RAM      [█████████████████░░░░░░░░░░░░░]  58.1%  (9.3 / 16.0 GB)
  Disk /   [████████████████████████░░░░░░]  79.4%  (238.1 / 300.0 GB)

  Uptime   3d 4h 12m

  All systems nominal.
──────────────────────────────────────────────────────
```

## Project structure

```
system-health-monitor/
├── monitor.py       # Main script — dashboard, metrics, alerting loop
├── alerter.py       # SMTP email module
├── requirements.txt
├── .env.example     # Template for SMTP credentials
├── .gitignore
└── README.md
```

## Why this project

Monitoring and alerting are core skills in any IT support or sysadmin role. This tool replicates a basic but realistic production pattern: collect metrics, compare against thresholds, notify on breach.
