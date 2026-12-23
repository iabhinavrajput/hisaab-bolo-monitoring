#!/usr/bin/env bash
# Every check that needs no cluster, the same here and in GitHub Actions. Needs Docker and Python 3.
set -euo pipefail
cd "$(dirname "$0")/.."

# Locked by digest: a tag can be moved to other code, a digest cannot.
HELM=alpine/helm@sha256:7a67b35df96f2ebc295072d4748a82853224c8ea70eed5aaddc107482d0589ba # 4.3.3
KUBECONFORM=ghcr.io/yannh/kubeconform@sha256:85dbef6b4b312b99133decc9c6fc9495e9fc5f92293d4ff3b7e1b30f5611823c # 0.7.0
SHELLCHECK=koalaman/shellcheck@sha256:61862eba1fcf09a484ebcc6feea46f1782532571a34ed51fedf90dd25f925a8d # 0.11.0
PROMETHEUS=prom/prometheus@sha256:a6f2ddb4d32d78318cb4b13444db5bc15121785be19b74599ae1067a9a20761c # 3.17.0
ALERTMANAGER=prom/alertmanager@sha256:4e3d029e69c7f61dd53a2b31a3dc427a2b81736cffca185c0854075e07969e36 # 0.35.1
ALLOY_IMAGE=grafana/alloy@sha256:b209f37fad4426ba7ce4bc9911a5b4db3d369502543558845c7d3699fd48fb74 # 1.23.0
CRDS=https://raw.githubusercontent.com/datreeio/CRDs-catalog/949aa8790a8382b195262b7b0655f7c91989fb62
conform() {
  docker run --rm -i "$KUBECONFORM" -strict -summary -kubernetes-version 1.35.0 -schema-location default \
    -schema-location "$CRDS/{{.Group}}/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json" -
}

echo "== scripts"
docker run --rm -v "$PWD:/repo:ro" -w /repo "$SHELLCHECK" scripts/*.sh
python3 -m py_compile scripts/*.py

echo "== dashboard and alerts are the ones that the scripts make"
OUT=$(mktemp -d "$PWD/.check-XXXXXX") # in here, as Docker on a Mac may see only your own folders
trap 'rm -rf "$OUT" scripts/__pycache__' EXIT
chmod 755 "$OUT" # the containers below read it as another user
for name in dashboard alerts; do
  cp "app/$name.json" "$OUT/before.json"
  "scripts/make-$name.py"
  diff "$OUT/before.json" "app/$name.json" || { echo "Run scripts/make-$name.py and commit the result"; exit 1; }
done

echo "== the alerts fire when they should, and only then"
python3 -c 'import json; print(json.dumps(json.load(open("app/alerts.json"))["spec"]))' > "$OUT/rules.json"
cp tests/alerts.yaml "$OUT/tests.yaml"
docker run --rm -v "$OUT:/t:ro" -w /t --entrypoint promtool "$PROMETHEUS" check rules rules.json
docker run --rm -v "$OUT:/t:ro" -w /t --entrypoint promtool "$PROMETHEUS" test rules tests.yaml
grep -o 'runbooks/[a-z-]*\.md' app/alerts.json | sort -u | while read -r book; do
  [[ -f $book ]] || { echo "An alert links to $book, which does not exist"; exit 1; }
done

echo "== Kubernetes accepts it"
conform < app/podmonitor.yaml
conform < app/alerts.json
# The chart and its version, as scripts/up.sh installs them.
CHART=$(sed -n 's/^CHART=//p' scripts/up.sh)
VERSION=$(sed -n 's/^VERSION=.*@//p' scripts/up.sh)
docker run --rm -v "$PWD:/repo:ro" -w /repo "$HELM" template monitoring "$CHART@$VERSION" -n monitoring \
  --kube-version 1.35.0 -f prometheus/values.yaml > "$OUT/chart.yaml"
conform < "$OUT/chart.yaml"
for pair in LOKI:loki ALLOY:alloy; do
  name=${pair#*:}
  chart=$(sed -n "s/^${pair%:*}=\\([^ ]*\\).*/\\1/p" scripts/up.sh)
  docker run --rm -v "$PWD:/repo:ro" -w /repo "$HELM" template "$name" "$chart" -n monitoring \
    --kube-version 1.35.0 -f "logs/$name.yaml" > "$OUT/$name.yaml"
  conform < "$OUT/$name.yaml"
done
conform < load/pod.yaml

echo "== Alloy accepts its settings"
sed -n '/^  config.alloy: |-*$/,/^---/p' "$OUT/alloy.yaml" | sed -e 1d -e '/^---/d' -e 's/^    //' > "$OUT/config.alloy"
[[ -s $OUT/config.alloy ]]
docker run --rm -v "$OUT:/t:ro" "$ALLOY_IMAGE" validate /t/config.alloy

echo "== Alertmanager accepts its settings"
sed -n 's/^ *alertmanager\.yaml: *"\(.*\)"$/\1/p' "$OUT/chart.yaml" | base64 -d > "$OUT/alertmanager.yaml"
[[ -s $OUT/alertmanager.yaml ]]
docker run --rm -v "$OUT:/t:ro" --entrypoint amtool "$ALERTMANAGER" check-config /t/alertmanager.yaml
echo "All checks passed"
