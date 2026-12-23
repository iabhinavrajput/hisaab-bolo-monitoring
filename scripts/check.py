#!/usr/bin/env python3
"""Is the monitoring telling the truth?  scripts/check.py [environment]

1. Prometheus reads every running copy of the app.
2. It counts right: we send an exact number of requests and look for exactly that many.
3. Every panel of the dashboard has data (a misspelled metric name gives an empty panel, no error).
4. Loki has the logs of every copy.
5. Grafana shows the dashboard and reaches Prometheus and Loki.
In hisaab-local it brings its own traffic. The other environments need some visitors for step 3.
"""
import base64
import json
import math
import pathlib
import subprocess
import sys
import time
import urllib.request

import traffic
from cluster import ask, ask_logs, kubectl, number, wait_for

ENVIRONMENTS = ('hisaab-local', 'dev', 'staging', 'production')
# Only a known name goes into the commands below, never the text that was typed.
NS = next((e for e in ENVIRONMENTS if e == (sys.argv[1] if len(sys.argv) > 1 else ENVIRONMENTS[0])), None)
if NS is None:
    sys.exit(f'Choose one of: {", ".join(ENVIRONMENTS)}')
SENT = 200


failed = False


def report(ok, text):
    global failed
    failed = failed or not ok
    print('PASS ' if ok else 'FAIL ', text, flush=True)


pods = kubectl('-n', NS, 'get', 'pods', '-l', 'app.kubernetes.io/name=hisaab-bolo', '--field-selector=status.phase=Running',
               '-o', 'jsonpath={.items[*].metadata.name}').split()
if not pods:
    sys.exit(f'No running copy of the app in {NS}')


if NS == traffic.NS:
    traffic.start([10], 90)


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
panels = [p for p in dashboard['panels'] if p['datasource']['type'] == 'prometheus']
for panel in panels:
    for target in panel['targets']:
        query = target['expr'].replace('$namespace', NS).replace('$__rate_interval', '1m')
        values = [float(r['value'][1]) for r in ask(query)]
        if not values or any(math.isnan(v) for v in values):
            empty.append((panel['title'], query))
report(not empty, f'{len(panels) - len({title for title, _ in empty})} of {len(panels)} panels with numbers have data')
for title, query in empty:
    print(f'       {title}: {query}')
if NS == traffic.NS:
    traffic.stop()

# Every copy writes one line when it starts, so that line must be there for each of them.
started = f'sum by (pod) (count_over_time({{namespace="{NS}",container="app"}} |= "Hisaab Bolo running" [72h]))'


def in_loki():
    return {r['metric']['pod'] for r in ask_logs(started)} & set(pods)


wait_for(lambda: in_loki() == set(pods), 30)
report(in_loki() == set(pods), f'Loki has the logs of {len(in_loki())} of {len(pods)} copies')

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
    for name in ('Prometheus', 'Loki'):
        report(grafana(f'/api/datasources/uid/{name.lower()}/health')['status'] == 'OK', f'Grafana reaches {name}')
finally:
    tunnel.terminate()
sys.exit(failed)
