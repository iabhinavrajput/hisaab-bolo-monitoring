#!/usr/bin/env python3
"""Does a real outage reach Slack?  scripts/check-alerts.py   (about two minutes)

Stops every copy of the app in hisaab-local (never another environment), measures how long it takes
until Slack has the message, starts the app again and waits for "Solved". Times count from the
moment the app was stopped, or started.
"""
import json
import subprocess
import sys
import time
import urllib.parse

NS = 'hisaab-local'
PROXY = '/api/v1/namespaces/monitoring/services/'


def kubectl(*args):
    return subprocess.run(['kubectl', '--context', 'kind-hisaab', *args], check=True, capture_output=True, text=True, timeout=60).stdout


def deliveries():
    """Messages handed over, and failed ones, since Alertmanager started."""
    found = {'alertmanager_notifications_total': 0.0, 'alertmanager_notifications_failed_total': 0.0}
    for line in kubectl('get', '--raw', PROXY + 'monitoring-alertmanager:http-web/proxy/metrics').splitlines():
        name = line.split('{')[0]
        if name in found and 'integration="slack"' in line:
            found[name] += float(line.rsplit(' ', 1)[1])
    sent, failed = found.values()
    return sent - failed, failed


def firing():
    alerts = json.loads(kubectl('get', '--raw', PROXY + 'monitoring-alertmanager:http-web/proxy/api/v2/alerts?' + urllib.parse.urlencode({'active': 'true'})))
    return {(a['labels']['alertname'], a['labels'].get('namespace')) for a in alerts}


def down():
    return ('HisaabDown', NS) in firing()


def scale(copies):
    kubectl('-n', NS, 'scale', 'deployment/hisaab-bolo', f'--replicas={copies}')


def wait_for(check, seconds):
    start = time.time()
    while time.time() - start < seconds:
        if check():
            return time.time() - start
        time.sleep(1)
    return None


def report(took, text):
    print(f'PASS  {text} after {took:.0f} s' if took is not None else f'FAIL  not: {text}', flush=True)
    return took is not None


copies = int(kubectl('-n', NS, 'get', 'deployment/hisaab-bolo', '-o', 'jsonpath={.spec.replicas}'))
if copies == 0:
    sys.exit(f'The app in {NS} is already stopped')
if firing():  # Alertmanager only counts messages, so another alert's message would pass for ours
    sys.exit(f'Not now, something is really wrong: {sorted(firing())}')
before, refused = deliveries()
start = time.time()
scale(0)
try:
    good = report(wait_for(down, 150), 'the outage is noticed')
    # Alertmanager waits a few seconds for other alerts, to send one message for all
    good = good and report(wait_for(lambda: deliveries()[0] > before, 60) and time.time() - start, 'the message is in Slack')
finally:
    between = deliveries()[0]
    start = time.time()
    scale(copies)
if good:
    good = report(wait_for(lambda: not down(), 90), 'the app is back and the alert ends')
    good = report(wait_for(lambda: deliveries()[0] > between, 120) and time.time() - start, '"Solved" is in Slack') and good
if deliveries()[1] > refused:
    print('      Slack did not accept some messages. Is the link set? scripts/slack.sh')
sys.exit(not good)
