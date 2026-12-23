#!/usr/bin/env bash
# Connects the alerts to a Slack channel. Asks for the webhook link, which is a password: it is not
# shown while you paste it, not saved in a file, and not visible in the list of running programs.
#   Get one: https://api.slack.com/apps > your app > Incoming Webhooks > Add New Webhook
set -euo pipefail
k() { kubectl --context kind-hisaab -n monitoring "$@"; }

read -rsp "Paste the webhook link (it stays invisible) and press Enter: " URL
echo
if [[ ! $URL =~ ^https://hooks\.slack\.com/services/[A-Za-z0-9/]+$ ]]; then
  echo "That is not a Slack webhook link: it starts with https://hooks.slack.com/services/" >&2
  exit 1
fi
if ! curl -fsS -m 15 -o /dev/null -H 'Content-Type: application/json' \
  -d '{"text":"The alerts of hisaab-bolo arrive here from now on."}' --config <(printf 'url = "%s"\n' "$URL"); then
  echo "Slack refused it, so nothing was changed. Make a new webhook and try again." >&2
  exit 1
fi
k create secret generic slack-webhook --from-file=url=<(printf %s "$URL") --dry-run=client -o yaml | k apply -f - >/dev/null
k delete pod -l app.kubernetes.io/name=alertmanager --wait=false >/dev/null # reads the new link at once
echo "Done: a first message is in the channel. To see a real alert: scripts/check-alerts.py"
