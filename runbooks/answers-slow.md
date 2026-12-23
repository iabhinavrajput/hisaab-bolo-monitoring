# Answers are slow

Alerts: `HisaabSlowNow` (critical), `HisaabSlowForHours` and `HisaabDatabaseQueue` (warnings)

**What visitors notice:** the app works, but it makes them wait.

Open the dashboard in Grafana, choose the environment, and look in this order:

| Panel | What it tells | What to do |
|---|---|---|
| Requests waiting for the database | Above 0: the database, or the number of connections, is the limit | Look for a slow query (below). More copies would make this worse |
| Event loop delay | Above 0.1 s: the copies are too busy | Raise `replicas` in `envs/<environment>.yaml` of the platform repository |
| Slowest routes | Only one route: the rest is fine | Find out what changed in that route |
| Requests per second | Much more than usual | More copies, and find out who asks |
| Memory per copy | Close to 256 MB | Restart one copy after the other: `kubectl argo rollouts restart`, then look for the leak |

What the database is doing now (local clusters; on AWS connect to RDS instead):

```bash
NS=production
kubectl --context kind-hisaab -n $NS exec postgres-0 -- psql -U hisaab -c \
  "select pid, now() - query_start as since, state, left(query, 80) from pg_stat_activity where state <> 'idle' order by since desc"
```

**It is over when** Slack says "Solved".
