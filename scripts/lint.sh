#!/usr/bin/env bash
# Every check that needs no cluster, the same here and in GitHub Actions. Needs Docker and Python 3.
set -euo pipefail
cd "$(dirname "$0")/.."

# Locked by digest: a tag can be moved to other code, a digest cannot.
HELM=alpine/helm@sha256:7a67b35df96f2ebc295072d4748a82853224c8ea70eed5aaddc107482d0589ba # 4.3.3
KUBECONFORM=ghcr.io/yannh/kubeconform@sha256:85dbef6b4b312b99133decc9c6fc9495e9fc5f92293d4ff3b7e1b30f5611823c # 0.7.0
SHELLCHECK=koalaman/shellcheck@sha256:61862eba1fcf09a484ebcc6feea46f1782532571a34ed51fedf90dd25f925a8d # 0.11.0
CRDS=https://raw.githubusercontent.com/datreeio/CRDs-catalog/949aa8790a8382b195262b7b0655f7c91989fb62
conform() {
  docker run --rm -i "$KUBECONFORM" -strict -summary -kubernetes-version 1.35.0 -schema-location default \
    -schema-location "$CRDS/{{.Group}}/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json" -
}

echo "== scripts"
docker run --rm -v "$PWD:/repo:ro" -w /repo "$SHELLCHECK" scripts/*.sh
python3 -m py_compile scripts/check.py

echo "== the dashboard is the one that the script makes"
OUT=$(mktemp -d)
trap 'rm -rf "$OUT" scripts/__pycache__' EXIT
cp app/dashboard.json "$OUT/before.json"
python3 scripts/make-dashboard.py
diff "$OUT/before.json" app/dashboard.json || { echo "Run scripts/make-dashboard.py and commit the result"; exit 1; }

echo "== Kubernetes accepts it"
conform < app/podmonitor.yaml
# The chart and its version, as scripts/up.sh installs them.
CHART=$(sed -n 's/^CHART=//p' scripts/up.sh)
VERSION=$(sed -n 's/^VERSION=.*@//p' scripts/up.sh)
docker run --rm -v "$PWD:/repo:ro" -w /repo "$HELM" template monitoring "$CHART@$VERSION" -n monitoring \
  --kube-version 1.35.0 -f prometheus/values.yaml > "$OUT/chart.yaml"
conform < "$OUT/chart.yaml"
echo "All checks passed"
