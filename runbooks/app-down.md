# The app is down, or keeps restarting

Alerts: `HisaabDown`, `HisaabRestarting`, `HisaabNotMeasured`, `KubernetesNotMeasured`

**What visitors notice:** `HisaabDown` means nobody can use the app. With the others it may still work, perhaps with fewer copies.

Put the environment from the message into `NS`:

```bash
NS=production
kubectl --context kind-hisaab -n $NS get pods
kubectl --context kind-hisaab -n $NS get events --sort-by=.lastTimestamp | tail -20
```

| You see | Likely reason | What to do |
|---|---|---|
| No pods of the app | Somebody scaled it to 0, or removed it | Press Sync for this environment in ArgoCD |
| `CrashLoopBackOff` or `Error` | The new version or a setting is broken | `kubectl -n $NS logs <pod> --previous`, then go back to the last version (below) |
| `ImagePullBackOff` | Wrong image name, or the registry cannot be reached | Compare `image` in `envs/$NS.yaml` with the published images |
| `OOMKilled` in `describe pod` | More than 256 MB of memory | Look at "Memory per copy" in Grafana: a sudden step is a new version, a slope is a leak |
| `Pending` | No machine has room | `kubectl describe pod` names what is missing |
| `Running`, but `0/1` | The app runs, but most likely its database does not | "Errors and warnings in the logs" at the end of the dashboard says `Database not reachable`? Then `kubectl -n $NS get statefulset,pod`, and start `postgres` again |
| All `Running` and ready, only `HisaabNotMeasured` | The metrics port cannot be reached | The app works. Repair it the same day, as the other alerts see nothing there |
| `KubernetesNotMeasured` | kube-state-metrics stopped | Look at the pods yourself, then at `kubectl -n monitoring get pods`; `scripts/up.sh` puts it back |

**Go back to the last version:** revert the commit that changed `envs/$NS.yaml` in [hisaab-bolo-platform](https://github.com/iabhinavrajput/hisaab-bolo-platform). Dev and staging follow by themselves; production needs Sync in ArgoCD.

**It is over when** Slack says "Solved".
