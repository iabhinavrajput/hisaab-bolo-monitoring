#!/usr/bin/env python3
"""Breaks something on purpose, with visitors on the app, and measures what they notice.

  scripts/break.py crash      one of the two copies ends without a warning (about 1 minute)
  scripts/break.py database   the database stops until the alert is in Slack, then starts again (about 3 minutes)

Only in hisaab-local. The numbers of a run belong into a report in incidents/.
"""
import json
import subprocess
import sys
import time

import traffic
from cluster import deliveries, firing, kubectl, wait_for

NS = traffic.NS
RATE = 20  # requests per second


def say(text):
    print(text, flush=True)


def since(start):
    return f'{time.time() - start:.0f} s'


def ready():
    return kubectl('-n', NS, 'get', 'deployment/hisaab-bolo', '-o', 'jsonpath={.status.readyReplicas}') or '0'


def down():
    return ('HisaabDown', NS) in firing()


def crash():
    """Ends the program at once, like a crash. Deleting the pod would let it finish its requests first."""
    pod = json.loads(kubectl('-n', NS, 'get', 'pods', '-l', 'app.kubernetes.io/name=hisaab-bolo', '-o', 'json'))['items'][0]
    container = pod['status']['containerStatuses'][0]['containerID'].removeprefix('containerd://')
    start = time.time()
    # The machines of the local cluster are Docker containers.
    subprocess.run(['docker', 'exec', pod['spec']['nodeName'], 'crictl', 'stop', '--timeout', '0', container],
                   check=True, capture_output=True, timeout=30)
    noticed = wait_for(lambda: ready() != '2', 20) is not None
    good = wait_for(lambda: ready() == '2', 90) is not None and noticed
    say(f'Two copies again after {since(start)}' if good else 'NOT seen to go down and come back')
    return start, good


def stop_database():
    before, _ = deliveries()
    start = time.time()
    kubectl('-n', NS, 'scale', 'statefulset/postgres', '--replicas=0')
    try:
        good = wait_for(down, 150) is not None
        say(f'Alert after {since(start)}' if good else 'NO alert')
        good = good and wait_for(lambda: deliveries()[0] > before, 60) is not None
        say(f'Message in Slack after {since(start)}' if good else 'NO message in Slack')
    finally:
        back = time.time()
        kubectl('-n', NS, 'scale', 'statefulset/postgres', '--replicas=1')
    good = wait_for(lambda: ready() == '2', 90) is not None and good
    say(f'Database started again; both copies ready after {since(back)}')
    good = wait_for(lambda: not down(), 60) is not None and good
    say(f'Alert over after {since(back)}')
    return start, good


FAILURES = {'crash': (crash, 45), 'database': (stop_database, 200)}
wanted = next((name for name in FAILURES if sys.argv[1:] == [name]), None)
if wanted is None:
    sys.exit(__doc__)
if ready() != '2' or firing():
    sys.exit(f'Not now: {ready()} of 2 copies are ready, alerts: {sorted(firing())}')

breaking, seconds = FAILURES[wanted]
traffic.start([RATE], seconds)
try:
    time.sleep(12)  # visitors first
    start, good = breaking()
    result = traffic.result(seconds + 90)
finally:
    traffic.stop()
step = result['steps'][0]
say(f'{step["failed"]} of {step["requests"]} requests failed')
if result['firstFailure']:
    say(f'First failure {result["firstFailure"] / 1000 - start:.1f} s after the break, last one {result["lastFailure"] / 1000 - start:.1f} s after it')
lost = result['saved'] - result['found']
say(f'{result["saved"]:.0f} entries were confirmed as saved, {result["found"]:.0f} are in the database' + (f': {lost:.0f} LOST' if lost > 0 else ''))
sys.exit(not good or lost > 0)
