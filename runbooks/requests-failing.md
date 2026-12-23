# Requests are failing

Alerts: `HisaabFailingNow` (critical), `HisaabFailingForHours` (warning)

**What visitors notice:** some of their requests end with an error, and an entry may not have been saved.

1. Open the dashboard in Grafana and choose the environment. **When did it start, and what changed then?** Compare with the last commits in [hisaab-bolo-platform](https://github.com/iabhinavrajput/hisaab-bolo-platform/commits/main).
2. Which requests fail? In Grafana under Explore, with the right environment:

   ```promql
   sum by (route, code) (rate(http_request_duration_seconds_count{namespace="production",code=~"5.."}[5m]))
   ```

3. Read the errors:

   ```bash
   NS=production
   kubectl --context kind-hisaab -n $NS logs -l app.kubernetes.io/name=hisaab-bolo --since=15m --prefix | grep -i error | tail -30
   ```

| You see | Likely reason | What to do |
|---|---|---|
| It started with a new version | The version | Revert its commit in the platform repository. A canary normally does this by itself |
| Every route that reads or saves fails | The database | `kubectl -n $NS get pod postgres-0` and its logs |
| Only one route | A bug, or a service that this route calls | The logs of that route |
| Only one copy ("Requests per copy") | That copy | Delete the pod; a new one takes its place |

**It is over when** Slack says "Solved". For the critical alert that is up to 5 minutes after the last failure.
