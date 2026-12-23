"""What the scripts here share: asking the local cluster, Prometheus, Alertmanager and Loki."""
import json
import subprocess
import time
import urllib.parse

MONITORING = '/api/v1/namespaces/monitoring/services/'


def kubectl(*args, stdin=None):
    # The cluster is always named, so another one is never touched by mistake.
    return subprocess.run(['kubectl', '--context', 'kind-hisaab', *args], input=stdin, check=True,
                          capture_output=True, text=True, timeout=60).stdout


def get(service, path, **query):
    return kubectl('get', '--raw', f'{MONITORING}{service}/proxy{path}' + (f'?{urllib.parse.urlencode(query)}' if query else ''))


def ask(query):
    return json.loads(get('monitoring-prometheus:http-web', '/api/v1/query', query=query))['data']['result']


def ask_logs(query):
    return json.loads(get('loki:3100', '/loki/api/v1/query', query=query))['data']['result']


def number(query):
    found = ask(query)
    return float(found[0]['value'][1]) if found else 0.0


def firing():
    """Active alerts, as (name, environment)."""
    alerts = json.loads(get('monitoring-alertmanager:http-web', '/api/v2/alerts', active='true'))
    return {(a['labels']['alertname'], a['labels'].get('namespace')) for a in alerts}


def deliveries():
    """Slack messages handed over, and failed ones, since Alertmanager started."""
    found = {'alertmanager_notifications_total': 0.0, 'alertmanager_notifications_failed_total': 0.0}
    for line in get('monitoring-alertmanager:http-web', '/metrics').splitlines():
        name = line.split('{')[0]
        if name in found and 'integration="slack"' in line:
            found[name] += float(line.rsplit(' ', 1)[1])
    sent, failed = found.values()
    return sent - failed, failed


def wait_for(check, seconds):
    """The seconds until check() is true, or None."""
    start = time.time()
    while time.time() - start < seconds:
        if check():
            return time.time() - start
        time.sleep(1)
    return None
