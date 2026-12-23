"""Runs load/load.js inside the cluster, against hisaab-local only."""
import json
import pathlib

from cluster import kubectl, wait_for

NS = 'hisaab-local'
LOAD = pathlib.Path(__file__).parent.parent / 'load'


def start(steps, seconds):
    """steps: requests per second, one after the other, each for so many seconds."""
    stop()
    script = kubectl('-n', NS, 'create', 'configmap', 'k6', f'--from-file={LOAD / "load.js"}', '--dry-run=client', '-o', 'yaml')
    kubectl('-n', NS, 'apply', '-f', '-', stdin=script)
    pod = (LOAD / 'pod.yaml').read_text().replace('$STEPS', ','.join(map(str, steps))).replace('$SECONDS', str(seconds))
    kubectl('-n', NS, 'apply', '-f', '-', stdin=pod)
    kubectl('-n', NS, 'wait', '--for=condition=Ready', 'pod/k6', '--timeout=50s')


def phase():
    return kubectl('-n', NS, 'get', 'pod', 'k6', '-o', 'jsonpath={.status.phase}')


def result(seconds):
    """Waits for the end and returns what load.js counted."""
    wait_for(lambda: phase() in ('Succeeded', 'Failed'), seconds)
    lines = kubectl('-n', NS, 'logs', 'k6').splitlines()
    found = [line for line in lines if line.startswith('RESULT ')]
    if not found:
        raise SystemExit('k6 gave no result:\n' + '\n'.join(lines[-10:]))
    stop()
    return json.loads(found[-1][len('RESULT '):])


def stop():
    kubectl('-n', NS, 'delete', 'pod/k6', 'configmap/k6', '--ignore-not-found', '--grace-period=1')
