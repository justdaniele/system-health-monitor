"""
alerter.py — Alert notifications for System Health Monitor.

Supports two channels in parallel:
  - Email via SMTP
  - Slack via Incoming Webhook

Both are opt-in and configured entirely through environment variables.
If neither is configured, alerts are silently skipped so the monitor
continues to work in a terminal-only setup.

--- EMAIL env vars (all required to enable email) ---
    SMTP_HOST       e.g. smtp.gmail.com
    SMTP_PORT       e.g. 587
    SMTP_USER       your sending address
    SMTP_PASSWORD   your SMTP password or app password
    ALERT_TO        recipient(s), comma-separated

Optional:
    SMTP_FROM       display name/address (defaults to SMTP_USER)

--- SLACK env vars (all required to enable Slack) ---
    SLACK_WEBHOOK_URL   the Incoming Webhook URL from your Slack app

How to get a Slack webhook URL:
    1. Go to api.slack.com/apps → Create New App → From scratch
    2. Add feature: Incoming Webhooks → Activate
    3. Click "Add New Webhook to Workspace" → pick a channel
    4. Copy the webhook URL into SLACK_WEBHOOK_URL
"""

import json
import os
import smtplib
import socket
import urllib.request
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText


# ---------------------------------------------------------------------------
# Shared helper
# ---------------------------------------------------------------------------

def _hostname() -> str:
    return socket.gethostname()


# ---------------------------------------------------------------------------
# Email
# ---------------------------------------------------------------------------

def _email_config() -> dict | None:
    """Return email config dict if all required vars are set, else None."""
    keys = ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD", "ALERT_TO")
    config = {k: os.environ.get(k) for k in keys}
    if not all(config.values()):
        return None
    config["SMTP_FROM"] = os.environ.get("SMTP_FROM", config["SMTP_USER"])
    config["SMTP_PORT"] = int(config["SMTP_PORT"])
    return config


def _build_email(alerts: list[str], timestamp: str, config: dict) -> MIMEMultipart:
    """Construct the MIME email message."""
    hostname = _hostname()
    recipients = [a.strip() for a in config["ALERT_TO"].split(",")]

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"[ALERT] System Health — {len(alerts)} issue(s) on {hostname}"
    msg["From"]    = config["SMTP_FROM"]
    msg["To"]      = ", ".join(recipients)

    # Plain text
    plain = "\n".join([
        "System Health Monitor — Alert Report",
        f"Host:      {hostname}",
        f"Timestamp: {timestamp}",
        f"Alerts:    {len(alerts)}",
        "",
        *[f"  • {a}" for a in alerts],
        "",
        "-- System Health Monitor",
    ])

    # HTML
    rows = "".join(
        f'<tr><td style="padding:6px 12px;border-bottom:1px solid #2d333b;">⚠ {a}</td></tr>'
        for a in alerts
    )
    html = f"""
    <html><body style="font-family:system-ui,sans-serif;background:#0d1117;color:#c9d1d9;padding:24px;">
      <h2 style="color:#f0f6fc;border-left:4px solid #e74c3c;padding-left:12px;margin-bottom:16px;">
        System Health Alert
      </h2>
      <table style="font-size:13px;color:#8b949e;margin-bottom:20px;">
        <tr><td style="padding:2px 8px 2px 0;"><b>Host</b></td><td>{hostname}</td></tr>
        <tr><td style="padding:2px 8px 2px 0;"><b>Time</b></td><td>{timestamp}</td></tr>
        <tr><td style="padding:2px 8px 2px 0;"><b>Alerts</b></td><td>{len(alerts)}</td></tr>
      </table>
      <table style="width:100%;border-collapse:collapse;background:#161b22;
                    border:1px solid #30363d;border-radius:6px;overflow:hidden;">
        {rows}
      </table>
      <p style="margin-top:20px;font-size:12px;color:#484f58;">— System Health Monitor</p>
    </body></html>
    """

    msg.attach(MIMEText(plain, "plain"))
    msg.attach(MIMEText(html, "html"))
    msg["X-Recipients"] = ", ".join(recipients)
    return msg


def _send_email(alerts: list[str], timestamp: str) -> None:
    """Send an email alert. Skips silently if env vars are not configured."""
    config = _email_config()
    if not config:
        return  # email not configured — skip

    try:
        msg        = _build_email(alerts, timestamp, config)
        recipients = [a.strip() for a in config["ALERT_TO"].split(",")]

        with smtplib.SMTP(config["SMTP_HOST"], config["SMTP_PORT"]) as server:
            server.ehlo()
            server.starttls()
            server.login(config["SMTP_USER"], config["SMTP_PASSWORD"])
            server.sendmail(config["SMTP_FROM"], recipients, msg.as_string())

        print(f"  [email] Alert sent to: {config['ALERT_TO']}")

    except smtplib.SMTPAuthenticationError:
        print("  [email] Failed — check SMTP_USER / SMTP_PASSWORD.")
    except smtplib.SMTPException as exc:
        print(f"  [email] Failed — {exc}")
    except OSError as exc:
        print(f"  [email] Failed — could not connect to {config['SMTP_HOST']}: {exc}")


# ---------------------------------------------------------------------------
# Slack
# ---------------------------------------------------------------------------

def _slack_webhook_url() -> str | None:
    """Return the Slack webhook URL if configured, else None."""
    return os.environ.get("SLACK_WEBHOOK_URL") or None


def _build_slack_payload(alerts: list[str], timestamp: str) -> dict:
    """
    Build a Slack Block Kit message payload.
    Produces a structured card with a header, metadata, and one row per alert.
    """
    hostname = _hostname()

    alert_text = "\n".join(f"• {a}" for a in alerts)

    payload = {
        "blocks": [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": f"🚨 System Health Alert — {len(alerts)} issue(s)",
                },
            },
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*Host*\n{hostname}"},
                    {"type": "mrkdwn", "text": f"*Time*\n{timestamp}"},
                ],
            },
            {"type": "divider"},
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*Triggered alerts:*\n```{alert_text}```",
                },
            },
            {
                "type": "context",
                "elements": [
                    {"type": "mrkdwn", "text": "Sent by *System Health Monitor*"},
                ],
            },
        ]
    }
    return payload


def _send_slack(alerts: list[str], timestamp: str) -> None:
    """Send a Slack alert via Incoming Webhook. Skips if not configured."""
    url = _slack_webhook_url()
    if not url:
        return  # Slack not configured — skip

    payload = json.dumps(_build_slack_payload(alerts, timestamp)).encode("utf-8")

    try:
        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status == 200:
                print("  [slack] Alert sent.")
            else:
                print(f"  [slack] Unexpected response: {resp.status}")

    except urllib.error.HTTPError as exc:
        print(f"  [slack] HTTP error: {exc.code} — {exc.reason}")
    except urllib.error.URLError as exc:
        print(f"  [slack] Could not reach Slack: {exc.reason}")
    except OSError as exc:
        print(f"  [slack] Network error: {exc}")


# ---------------------------------------------------------------------------
# Public interface
# ---------------------------------------------------------------------------

def send_alert(alerts: list[str], timestamp: str) -> None:
    """
    Dispatch alerts to all configured channels (email and/or Slack).

    Each channel is independent — if one fails or is not configured,
    the other still runs. Called from monitor.py when --email is passed.

    Args:
        alerts:    List of alert strings from check_alerts().
        timestamp: ISO-format timestamp from the metrics snapshot.
    """
    if not alerts:
        return

    _send_email(alerts, timestamp)
    _send_slack(alerts, timestamp)
