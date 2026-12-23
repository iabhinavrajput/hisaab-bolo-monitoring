#!/usr/bin/env python3
"""Is the monitoring telling the truth?  scripts/check.py [environment]

1. Prometheus reads every running copy of the app.
2. It counts right: we send an exact number of requests and look for exactly that many.
3. Every panel of the dashboard has data (a misspelled metric name gives an empty panel, no error).
4. Grafana shows the dashboard and reaches Prometheus.
Needs some traffic in the namespace, for example dev/load.yaml of hisaab-bolo-platform.
"""
import base64
import json
import math
import pathlib
import subprocess
import sys
import time
import urllib.parse
import urllib.request

ENVIRONMENTS = ('hisaab-local', 'dev', 'staging', 'production')
# Only a known name goes into the commands below, never the text that was typed.
NS = next((e for e in ENVIRONMENTS if e == (sys.argv[1] if len(sys.argv) > 1 else ENVIRONMENTS[0])), None)
if NS is None:
    sys.exit(f'Choose one of: {", ".join(ENVIRONMENTS)}')
SENT = 200


def kubectl(*args):
    return subprocess.run(['kubectl', '--context', 'kind-hisaab', *args], check=True, capture_output=True, text=True, timeout=60).stdout


def ask(query):
    path = '/api/v1/namespaces/monitoring/services/monitoring-prometheus:http-web/proxy/api/v1/query?'
    return json.loads(kubectl('get', '--raw', path + urllib.parse.urlencode({'query': query})))['data']['result']


def number(query):
    found = ask(query)
    return float(found[0]['value'][1]) if found else 0.0


def wait_for(check, seconds):
    end = time.time() + seconds
    while True:
        value = check()
        if value or time.time() > end:
            return value
        time.sleep(3)


failed = False


def report(ok, text):
    global failed
    failed = failed or not ok
    print('PASS ' if ok else 'FAIL ', text, flush=True)


pods = kubectl('-n', NS, 'get', 'pods', '-l', 'app.kubernetes.io/name=hisaab-bolo', '--field-selector=status.phase=Running',
               '-o', 'jsonpath={.items[*].metadata.name}').split()
if not pods:
    sys.exit(f'No running copy of the app in {NS}')


def seen():
    return {r['metric']['pod'] for r in ask(f'up{{namespace="{NS}",container="app"}} == 1')}


wait_for(lambda: set(pods) <= seen(), 60)
report(set(pods) <= seen(), f'Prometheus reads {len(seen() & set(pods))} of {len(pods)} copies')

# An address that does not exist: nobody else asks for it, and nothing is saved.
total = f'sum(http_request_duration_seconds_count{{namespace="{NS}",route="/api/other",code="404"}})'
before = number(total)
kubectl('-n', NS, 'exec', pods[0], '--', 'node', '-e',
        f'(async()=>{{for(let i=0;i<{SENT};i++)await (await fetch("http://hisaab-bolo/api/check")).text()}})()')
wait_for(lambda: number(total) - before >= SENT, 45)
time.sleep(16)  # one more reading: it must not count too many either
counted = number(total) - before
report(counted == SENT, f'{SENT} requests sent, {counted:.0f} counted')

dashboard = json.loads((pathlib.Path(__file__).parent.parent / 'app' / 'dashboard.json').read_text())
empty = []
for panel in dashboard['panels']:
    for target in panel['targets']:
        query = target['expr'].replace('$namespace', NS).replace('$__rate_interval', '1m')
        values = [float(r['value'][1]) for r in ask(query)]
        if not values or any(math.isnan(v) for v in values):
            empty.append(f'{panel["title"]}: {query}')
report(not empty, f'{len(dashboard["panels"]) - len(empty)} of {len(dashboard["panels"])} panels have data')
for line in empty:
    print('      ', line)

secret = json.loads(kubectl('-n', 'monitoring', 'get', 'secret', 'grafana-admin', '-o', 'json'))['data']
login = base64.b64encode(b':'.join(base64.b64decode(secret[k]) for k in ('admin-user', 'admin-password'))).decode()
# Port 0: any free one. kubectl prints which it took.
tunnel = subprocess.Popen(['kubectl', '--context', 'kind-hisaab', '-n', 'monitoring', 'port-forward', 'service/grafana', ':80'], stdout=subprocess.PIPE, text=True)
try:
    port = int(tunnel.stdout.readline().split(' -> ')[0].rsplit(':', 1)[1])  # "Forwarding from 127.0.0.1:54321 -> 3000"

    def grafana(path):
        request = urllib.request.Request(f'http://127.0.0.1:{port}{path}', headers={'Authorization': 'Basic ' + login})
        return json.loads(urllib.request.urlopen(request, timeout=15).read())

    report(grafana('/api/dashboards/uid/hisaab')['dashboard']['panels'] == dashboard['panels'], 'Grafana shows the dashboard of this folder')
    report(grafana('/api/datasources/uid/prometheus/health')['status'] == 'OK', 'Grafana reaches Prometheus')
finally:
    tunnel.terminate()
sys.exit(failed)
