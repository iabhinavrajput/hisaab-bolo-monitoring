#!/usr/bin/env bash
# Prometheus and Grafana on the local cluster made by hisaab-bolo-platform. Safe to run again.
set -euo pipefail
cd "$(dirname "$0")/.."
CTX=kind-hisaab # always named, so another cluster is never touched by mistake
NS=monitoring
CHART=oci://ghcr.io/prometheus-community/charts/kube-prometheus-stack
VERSION=96.9.4@sha256:f027df0648f5c6007a4d833b9ec89bbdca28a5eee051b4a5ef2b444d397ac128
k() { kubectl --context "$CTX" -n "$NS" "$@"; }

kubectl --context "$CTX" create namespace "$NS" --dry-run=client -o yaml | kubectl --context "$CTX" apply -f - >/dev/null
if ! k get secret grafana-admin >/dev/null 2>&1; then
  k create secret generic grafana-admin --from-literal=admin-user=admin --from-file=admin-password=<(openssl rand -hex 16 | tr -d '\n') >/dev/null
fi
helm upgrade --install monitoring "$CHART@${VERSION#*@}" --kube-context "$CTX" -n "$NS" \
  -f prometheus/values.yaml --wait --timeout 6m >/dev/null
k apply -k app
k get pods
cat <<EOF

Grafana:   kubectl --context $CTX -n $NS port-forward service/grafana 3001:80   then http://localhost:3001/d/hisaab
           name "admin", password: kubectl --context $CTX -n $NS get secret grafana-admin -o jsonpath='{.data.admin-password}' | base64 -d
EOF
