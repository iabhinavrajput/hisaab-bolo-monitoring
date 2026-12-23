# hisaab-bolo-monitoring

Monitoring and reliability setup for [hisaab-bolo](https://github.com/iabhinavrajput/hisaab-bolo) on Kubernetes: metrics, logs, alerts, load tests and practised failures.

**Status: work in progress.** It runs on the cluster from [hisaab-bolo-platform](https://github.com/iabhinavrajput/hisaab-bolo-platform). The checklist below shows what works today.

## Planned architecture

```mermaid
flowchart LR
  App[hisaab-bolo pods] -- metrics --> P[Prometheus]
  App -- logs --> L[Loki]
  P --> G[Grafana dashboards]
  L --> G
  P --> A[Alertmanager] --> S[Slack]
  K[k6 load tests] --> App
```

## Progress

- [x] `/metrics` endpoint in the app
- [x] Prometheus and Grafana on the cluster
- [ ] Loki for the logs
- [x] Two SLOs, availability and response time, with alerts for Slack
- [ ] k6 load tests
- [ ] Failure tests: stop a pod, stop the database
- [x] A runbook for every alert
- [ ] An incident report for each failure test, with detection and recovery times

## Run it

Needs the local cluster of [hisaab-bolo-platform](https://github.com/iabhinavrajput/hisaab-bolo-platform) with the app on it.

```bash
scripts/up.sh             # Prometheus, Alertmanager and Grafana; prints how to open them
scripts/check.py          # is it telling the truth? (needs some traffic)
scripts/slack.sh          # once: connect the alerts to a Slack channel
scripts/check-alerts.py   # stop the app for real: does the message arrive, and "Solved" after it?
```

`scripts/check.py` does not only ask whether Prometheus runs. It sends exactly 200 requests and expects exactly 200 to be counted, and it runs every query of the dashboard, because a misspelled metric gives an empty panel and no error.

| Choice | Why |
|---|---|
| Metrics on a port of their own | The public port never shows them, also where the app runs without Kubernetes. |
| Prometheus asks each pod, not the Service | The Service would lead to one random copy each time. |
| Route patterns as labels, never addresses or ids | No customer data in the metrics, and nobody can fill Prometheus's memory by asking for a million addresses. |
| Health checks left out of the error rate | Kubernetes asks every few seconds, and that would make a bad day look good. |
| 95% and 99% answer times, no average | An average hides the slow requests. |
| The dashboard comes from a short script | Its queries can be read and reviewed. |
| The standard chart with most of it switched off | It fits next to the app on a 4 GB Docker machine: about 600 MB in all. |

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

## Tools

Prometheus, Grafana, Loki, Alertmanager, k6
