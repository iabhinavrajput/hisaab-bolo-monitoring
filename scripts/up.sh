#!/usr/bin/env bash
# Prometheus, Alertmanager, Loki and Grafana on the local cluster made by hisaab-bolo-platform. Safe to run again.
set -euo pipefail
cd "$(dirname "$0")/.."
CTX=kind-hisaab # always named, so another cluster is never touched by mistake
NS=monitoring
CHART=oci://ghcr.io/prometheus-community/charts/kube-prometheus-stack
VERSION=96.9.4@sha256:f027df0648f5c6007a4d833b9ec89bbdca28a5eee051b4a5ef2b444d397ac128
LOKI=oci://ghcr.io/grafana-community/helm-charts/loki@sha256:cbb4a3f84a2b6e8f572858b8af6ad4965d9f3cba852f43f5be030c8a9756a929 # 22.6.0
ALLOY=oci://ghcr.io/grafana/helm-charts/alloy@sha256:6210a850475c0e6aaba496b07c6b9c1f5413444fb29b40b7a39f21a02a8094d7 # 1.17.0
k() { kubectl --context "$CTX" -n "$NS" "$@"; }

kubectl --context "$CTX" create namespace "$NS" --dry-run=client -o yaml | kubectl --context "$CTX" apply -f - >/dev/null
if ! k get secret grafana-admin >/dev/null 2>&1; then
  k create secret generic grafana-admin --from-literal=admin-user=admin --from-file=admin-password=<(openssl rand -hex 16 | tr -d '\n') >/dev/null
fi
# Without a real link the alerts are still made and shown, but every delivery fails, and is counted as failed.
if ! k get secret slack-webhook >/dev/null 2>&1; then
  k create secret generic slack-webhook --from-literal=url=http://127.0.0.1:9/not-set-yet >/dev/null
fi
helm upgrade --install monitoring "$CHART@${VERSION#*@}" --kube-context "$CTX" -n "$NS" \
  -f prometheus/values.yaml --wait --timeout 6m >/dev/null
helm upgrade --install loki "$LOKI" --kube-context "$CTX" -n "$NS" -f logs/loki.yaml --wait --timeout 3m >/dev/null
helm upgrade --install alloy "$ALLOY" --kube-context "$CTX" -n "$NS" -f logs/alloy.yaml --wait --timeout 3m >/dev/null
k apply -k app
k get pods
cat <<EOF

Grafana:   kubectl --context $CTX -n $NS port-forward service/grafana 3001:80   then http://localhost:3001/d/hisaab
           name "admin", password: kubectl --context $CTX -n $NS get secret grafana-admin -o jsonpath='{.data.admin-password}' | base64 -d
Alerts:    kubectl --context $CTX -n $NS port-forward service/monitoring-alertmanager 9093:9093   then http://localhost:9093
Slack:     scripts/slack.sh   (once; it asks for the link)
EOF
