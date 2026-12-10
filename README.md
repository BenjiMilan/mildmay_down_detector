# Mildmay Down Detector

The Mildmay is my fastest way to get home. Not if it's down though...

Every 5 minutes from 4pm to 6pm (London time) on weekdays, checks the TfL API for the Mildmay
line and sends a push notification via [ntfy](https://ntfy.sh) when the status **changes**.
No dependencies beyond Python 3.9+.

Each day starts assuming "Good Service", so you're notified the first time it goes bad, again
only if it changes (e.g. Minor -> Severe Delays), and once more when it's back to Good Service.
The last status seen is kept in `state.json`. If TfL can't be reached you get at most one
"check failed" notification per day.

## Setup

1. `config.env` holds your ntfy topic (see `config.env.example`). Keep the topic name secret:
   anyone who knows it can send to or read it.
2. Install the ntfy app (Android/iOS), tap **+** and subscribe to that topic on `ntfy.sh`.
3. `python3 check_mildmay.py --test` sends a test notification.
4. `python3 check_mildmay.py --force` checks the line right now (only notifies if there's a problem).

## Schedule

Installed in the crontab (`crontab -l`):

```
*/5 15-17 * * 1-5 /usr/bin/python3 /home/benjimilan/mildmay_down_detector/check_mildmay.py >> /home/benjimilan/mildmay_down_detector/check.log 2>&1
```

The Pi's clock is UTC, so cron runs every 5 minutes from 15:00 to 17:55 UTC and the script
only acts when it's 16:00-17:59 in London. That keeps the window at 4-6pm through both GMT and BST.

Results are logged to `check.log`.
