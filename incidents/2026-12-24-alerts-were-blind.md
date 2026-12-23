# An outage that nobody was told about

**Not planned.** Found on 24 December 2026 while testing the alerts in `hisaab-local`: the app was stopped for three and a half minutes, and no alert came.

**Cause:** the whole cluster had been restarted a minute before. When Prometheus is stopped suddenly, it cannot mark its last readings as old, and by default it goes on using them for five minutes. So it still saw two healthy copies that were long gone.

**How it was found:** `scripts/check-alerts.py` stops the app for real and waits for the message. A check that only asks "is Prometheus running?" would have passed. Replaying the query over the time of the outage showed the old values, up to exactly five minutes after the restart.

**What was changed**
- [x] Last readings count for one minute instead of five (`lookbackDelta`). New ones come every 15 seconds, so that is still four chances
- [x] Repeated under the same conditions, right after a sudden restart: noticed after 41 s
- [x] The script stops at the first step that fails. Before, it went on and reported "the alert is over" for an alert that never came
