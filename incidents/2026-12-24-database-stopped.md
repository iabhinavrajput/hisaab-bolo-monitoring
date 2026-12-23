# The database stopped

**Practised on purpose** on 24 December 2026 in `hisaab-local`, with 20 requests per second. Repeat it with `scripts/break.py database`.

**What visitors noticed:** for 63 seconds every request failed. No entry that the app had confirmed was lost.

| Time | What happened |
|---|---|
| 0 s | The database is stopped. 0.3 s later the first request fails |
| 52 s | `HisaabDown` fires: no copy of the app is ready |
| 62 s | The message is in Slack, with the link to the runbook |
| about 62 s | The database is started again |
| 63 s | Last failed request |
| 3 s after the start | Both copies are ready |
| 5 s after the start | The alert is over |

1,257 of 4,001 requests failed. 549 entries were confirmed as saved, and 549 are in the database.

**Cause:** the app needs its database for every request, and there is only one.

**What went well**
- The app did not crash or restart. It answered "database not reachable, try again" and took up its work again by itself.
- It never said "saved" when it was not.
- The logs named the reason at once: `Database not reachable`.

**What did not**
- Between the first failure and the message lies a minute. About 20 s of it is Kubernetes noticing that the pods are not ready, 30 s is the alert making sure, 10 s is Alertmanager collecting related alerts.
- The message says that the app is down, not that the database is the reason. The runbook leads there, with one step more than needed.

**What follows**
- [x] The dashboard shows errors from the logs of app and database, so the reason is on the same page
- [ ] On AWS: a second database that takes over (RDS Multi-AZ). It roughly doubles the price of the database, so it is a choice for real visitors
- [ ] An alert for the database itself
