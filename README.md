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
- [ ] Two SLOs, availability and response time, with alerts in Slack
- [ ] k6 load tests
- [ ] Failure tests: stop a pod, stop the database
- [ ] A runbook and an incident report for each failure, with detection and recovery times

## Run it

Needs the local cluster of [hisaab-bolo-platform](https://github.com/iabhinavrajput/hisaab-bolo-platform) with the app on it.

```bash
scripts/up.sh      # Prometheus and Grafana; prints how to open the dashboard
scripts/check.py   # is it telling the truth? (needs some traffic)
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

## Tools

Prometheus, Grafana, Loki, Alertmanager, k6
