# hisaab-bolo-monitoring

Monitoring and reliability setup for [hisaab-bolo](https://github.com/iabhinavrajput/hisaab-bolo) on Kubernetes: metrics, logs, alerts, load tests and practised failures.

**Status: design stage.** It will run on the cluster from [hisaab-bolo-platform](https://github.com/iabhinavrajput/hisaab-bolo-platform). The checklist below shows what works today.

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

- [ ] `/metrics` endpoint in the app
- [ ] Prometheus, Grafana and Loki on the cluster
- [ ] Two SLOs, availability and response time, with alerts in Slack
- [ ] k6 load tests
- [ ] Failure tests: stop a pod, stop the database
- [ ] A runbook and an incident report for each failure, with detection and recovery times

## Tools

Prometheus, Grafana, Loki, Alertmanager, k6
