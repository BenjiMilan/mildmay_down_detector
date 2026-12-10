#!/usr/bin/env python3
"""Watch the TfL Mildmay line on weekday evenings and send ntfy push notifications on changes.

Cron runs this every 5 minutes from 15:00-17:55 UTC on weekdays; the script only acts when
it's 16:00-17:59 in London, so the window is 4-6pm local time year-round (GMT/BST).

Each day starts assuming "Good Service". A notification is sent only when the status differs
from the last one seen that day, e.g. Good -> Minor Delays (notify), Minor -> Minor (silent),
Minor -> Severe Delays (notify), Severe -> Good Service (notify).

  --force   skip the time window check and check the line now
  --test    send a test notification (to check your phone is subscribed)
"""

import json
import sys
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
CONFIG_FILE = HERE / "config.env"
STATE_FILE = HERE / "state.json"
STATUS_URL = "https://api.tfl.gov.uk/Line/mildmay/Status"
STATUS_PAGE = "https://tfl.gov.uk/tube-dlr-overground/status/"
GOOD_SERVICE = 10  # TfL statusSeverity for "Good Service"
WINDOW_HOURS = (16, 17)  # London hours in which checks run (16:00-17:59)
USER_AGENT = "mildmay-down-detector"


def load_config():
    config = {}
    for line in CONFIG_FILE.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            config[key.strip()] = value.strip().strip('"').strip("'")
    return config


def load_state(today):
    """Return today's state, or a fresh one (baseline Good Service) if it's from another day."""
    try:
        state = json.loads(STATE_FILE.read_text())
        if state.get("date") == today:
            return state
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return {"date": today, "status": "Good Service", "failure_notified": False}


def save_state(state):
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state))
    tmp.replace(STATE_FILE)


def fetch_status():
    req = urllib.request.Request(STATUS_URL, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)
    return data[0]["lineStatuses"]


def notify(config, title, message, priority="high", tags="train,warning"):
    server = config.get("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
    req = urllib.request.Request(
        f"{server}/{config['NTFY_TOPIC']}",
        data=message.encode("utf-8"),
        headers={
            "User-Agent": USER_AGENT,
            "Title": title,
            "Priority": priority,
            "Tags": tags,
            "Click": STATUS_PAGE,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        resp.read()


def main():
    config = load_config()
    now = datetime.now(ZoneInfo("Europe/London"))
    stamp = f"{now:%Y-%m-%d %H:%M}"

    if "--test" in sys.argv:
        notify(config, "Mildmay detector test", "Notifications are working.",
               priority="default", tags="white_check_mark")
        print("Test notification sent")
        return

    if "--force" not in sys.argv and (now.hour not in WINDOW_HOURS or now.weekday() >= 5):
        return  # outside the weekday 4-6pm window

    state = load_state(now.date().isoformat())

    try:
        statuses = fetch_status()
    except Exception as exc:
        print(f"{stamp} could not fetch status: {exc}")
        if not state["failure_notified"]:  # only warn once per day about failures
            notify(config, "Mildmay line: status check failed",
                   f"Couldn't reach TfL to check the line ({exc}). Will keep trying until 6pm.",
                   priority="default", tags="question")
            state["failure_notified"] = True
            save_state(state)
        return

    problems = [s for s in statuses if s.get("statusSeverity") != GOOD_SERVICE]
    status = ", ".join(sorted({s["statusSeverityDescription"] for s in problems})) or "Good Service"

    if status == state["status"]:
        print(f"{stamp} {status} (unchanged, no notification)")
        return

    if problems:
        details = "\n\n".join(s.get("reason") or s["statusSeverityDescription"] for s in problems)
        notify(config, f"Mildmay line: {status}", details)
    else:
        notify(config, "Mildmay line: back to Good Service",
               f"Was: {state['status']}. Now running normally.",
               priority="default", tags="train,white_check_mark")

    print(f"{stamp} {state['status']} -> {status}, notification sent")
    state["status"] = status
    save_state(state)


if __name__ == "__main__":
    main()
