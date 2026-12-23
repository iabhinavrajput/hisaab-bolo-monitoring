# hisaab-bolo-monitoring

Monitoring and reliability setup for [hisaab-bolo](https://github.com/iabhinavrajput/hisaab-bolo) on Kubernetes: metrics, logs, alerts, load tests and practised failures.

It runs on the local cluster from [hisaab-bolo-platform](https://github.com/iabhinavrajput/hisaab-bolo-platform).

| Broken on purpose, with visitors on the app | What they noticed |
|---|---|
| [One copy crashed](incidents/2026-12-24-app-crashed.md) | 1 of 901 requests failed; two copies again after 4 s |
| [The database stopped](incidents/2026-12-24-database-stopped.md) | Every request failed until it was back. Slack message after 62 s, app ready 3 s after the database started, no saved entry lost |
| Traffic was raised step by step | The goals hold up to 600 requests per second. At 800 answers get slow, and still none fails |

## How it fits together

```mermaid
flowchart LR
  App[hisaab-bolo pods] -- metrics --> P[Prometheus]
  App -- logs --> Y[Alloy] --> L[Loki]
  P --> G[Grafana dashboards]
  L --> G
  P --> A[Alertmanager] --> S[Slack]
  K[k6 load tests] --> App
```

## Run it

Needs the local cluster of [hisaab-bolo-platform](https://github.com/iabhinavrajput/hisaab-bolo-platform) with the app on it.

```bash
scripts/up.sh             # Prometheus, Alertmanager, Loki and Grafana; prints how to open them
scripts/check.py          # is it telling the truth?
scripts/slack.sh          # once: connect the alerts to a Slack channel
scripts/check-alerts.py   # stop the app for real: does the message arrive, and "Solved" after it?
scripts/load.py           # how much traffic can the app take and keep its goals?
scripts/break.py crash    # one copy ends without a warning
scripts/break.py database # the database stops until the alert is in Slack
```

`scripts/check.py` does not only ask whether Prometheus runs. It sends exactly 200 requests and expects exactly 200 to be counted, and it runs every query of the dashboard, because a misspelled metric gives an empty panel and no error. It also looks for the logs of every copy.

| Choice | Why |
|---|---|
| Metrics on a port of their own | The public port never shows them, also where the app runs without Kubernetes. |
| Prometheus asks each pod, not the Service | The Service would lead to one random copy each time. |
| Route patterns as labels, never addresses or ids | No customer data in the metrics, and nobody can fill Prometheus's memory by asking for a million addresses. |
| Health checks left out of the error rate | Kubernetes asks every few seconds, and that would make a bad day look good. |
| 95% and 99% answer times, no average | An average hides the slow requests. |
| The dashboard comes from a short script | Its queries can be read and reviewed. |
| The standard chart with most of it switched off | Everything together, logs included, uses about 850 MB. The local cluster needs a Docker machine with 6 GB. |

## Load test

`scripts/load.py` raises the traffic every 12 seconds. One in five requests saves an entry.

| Requests per second | Failed | 95% answered within |
|---|---|---|
| 100 | 0 | 4 ms |
| 200 | 0 | 27 ms |
| 400 | 0 | 257 ms |
| 600 | 0 | 102 ms |
| 800 asked, 728 answered | 0 | 754 ms |

All 6,563 entries that were confirmed as saved were in the database. These are the numbers of one laptop, where app, database, monitoring and the load generator share two processors, and they move from run to run: another run answered 400 per second within 5 ms. They show where it bends, not what a real server can do.

## Goals and alerts

| Goal over 30 days | What may go wrong (the error budget) |
|---|---|
| 99.5% of requests are answered without a server error | 0.5% of requests |
| 95% of requests are answered within 0.3 seconds | 5% of requests |

Nobody is called for a single error. An alert comes when the budget is being used up too fast:

| Alert | When | Slack says |
|---|---|---|
| `HisaabFailingNow`, `HisaabSlowNow` | More than 14.4 times too fast, over 1 hour and 5 minutes: 2% of the month's budget in one hour | Critical |
| `HisaabFailingForHours`, `HisaabSlowForHours` | More than 6 times too fast, over 6 hours and 30 minutes | Warning |
| `HisaabDown` | No copy of the app has been ready for 30 seconds | Critical |
| `HisaabRestarting`, `HisaabDatabaseQueue` | The app keeps restarting; requests wait for a database connection | Warning |
| `HisaabNotMeasured`, `KubernetesNotMeasured` | The monitoring itself is blind | Warning |

- Every message links to a [runbook](runbooks): what visitors notice, where to look, what to do.
- One problem sends one message: while the app is down, its other alerts are held back.
- `tests/alerts.yaml` plays good and bad days to the alerts on every pull request. That includes the ones that must stay silent: a few errors inside the budget, three visitors at night, failing health checks, an environment that was removed.
- The Slack link is a password. It is typed into `scripts/slack.sh` and kept only in the cluster.
- Prometheus keeps 3 days of data here, enough for the alerts. A report about 30 days would need more storage.

## Incidents

| Report | |
|---|---|
| [The database stopped](incidents/2026-12-24-database-stopped.md) | Practised |
| [One copy of the app crashed](incidents/2026-12-24-app-crashed.md) | Practised |
| [An outage that nobody was told about](incidents/2026-12-24-alerts-were-blind.md) | Real: found by testing the alerts |

## What is not here

- A second copy of Prometheus, Loki or Alertmanager: on one laptop they would fail together.
- Traces. The app is one program with one database; its logs and numbers show where the time goes.
- Alerts when the whole cluster is gone. That needs something outside of it.

## Tools

Prometheus, Alertmanager, Grafana, Loki, Alloy, k6
