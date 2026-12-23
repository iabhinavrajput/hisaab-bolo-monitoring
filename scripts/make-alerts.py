#!/usr/bin/env python3
"""Writes app/alerts.json. Change this file, not the JSON: the same query is needed for four windows.

Two goals (SLOs) for every environment, over 30 days:
  availability   99.5% of requests are answered without a 5xx
  answer time    95% of requests are answered within 0.3 s
What may go wrong is the error budget: 0.5% and 5%. An alert fires when it is used up too fast,
measured over a long and a short window. The long one ignores a blip, the short one ends the
alert soon after the problem ends.
"""
import json
import pathlib

RUNBOOKS = 'https://github.com/iabhinavrajput/hisaab-bolo-monitoring/blob/main/runbooks/'
COUNT = 'http_request_duration_seconds_count'
BUCKET = 'http_request_duration_seconds_bucket'
USERS = 'route!="/api/health"'  # Kubernetes asks for it every few seconds: that would hide a bad day
APP = 'container="app",pod=~"hisaab-bolo-.*"'

# goal, share that may be bad, runbook, what the message says
GOALS = [
    ('failing', 0.005, 'requests-failing', 'of requests fail (goal: under 0.5%)'),
    ('slow', 0.05, 'answers-slow', 'of requests take longer than 0.3 s (goal: under 5%)'),
]
# how many times too fast, long window, short window, severity, end of the name, how long before it fires
SPEEDS = [
    (14.4, '1h', '5m', 'critical', 'Now', '1m'),      # 2% of the month's budget in one hour
    (6, '6h', '30m', 'warning', 'ForHours', '10m'),   # 5% in six hours
]


def rate(metric, labels, window):
    return f'sum by (namespace) (rate({metric}{{{labels}}}[{window}]))'


def share(goal, window):
    """The share of bad requests. Without traffic there is no value, and so no alert."""
    everything = rate(COUNT, USERS, window)
    if goal == 'failing':  # before the first 5xx that series does not exist: count it as 0
        bad = f'({rate(COUNT, USERS + ",code=~" + chr(34) + "5.." + chr(34), window)} or 0 * {everything})'
        return f'{bad} / ({everything} > 0)'
    return f'1 - {rate(BUCKET, USERS + ",le=" + chr(34) + "0.3" + chr(34), window)} / ({everything} > 0)'


def alert(name, query, wait, severity, summary, runbook):
    return {'alert': name, 'expr': query, 'for': wait, 'labels': {'severity': severity},
            'annotations': {'summary': summary, 'runbook_url': f'{RUNBOOKS}{runbook}.md'}}


def main():
    windows = ['5m', '30m', '1h', '6h']
    records = [{'record': f'hisaab:{goal}:share_{w}', 'expr': share(goal, w)} for goal, *_ in GOALS for w in windows]
    burning = []
    for goal, budget, runbook, text in GOALS:
        for times, long, short, severity, name, wait in SPEEDS:
            too_fast = ' and '.join(f'hisaab:{goal}:share_{w} > {times} * {budget}' for w in (long, short))
            # One failure among three visitors at night is no reason to wake anybody.
            enough = f'sum by (namespace) (increase({COUNT}{{{USERS}}}[{long}])) > 50'
            burning.append(alert(f'Hisaab{goal.capitalize()}{name}', f'{too_fast} and {enough}', wait, severity,
                                 f'{{{{ $value | humanizePercentage }}}} {text}', runbook))
    causes = [
        # Seen in the last hour, and now no copy is ready. Counting only the copies that exist
        # would stay silent when there is none at all. An environment that was removed is not down.
        alert('HisaabDown', f'count by (namespace) (last_over_time(kube_pod_container_status_ready{{{APP}}}[1h])) '
              f'unless count by (namespace) (kube_pod_container_status_ready{{{APP}}} == 1) '
              'and on (namespace) kube_namespace_status_phase{phase="Active"} == 1', '30s', 'critical',
              'No copy of the app is ready', 'app-down'),
        alert('HisaabRestarting', f'sum by (namespace) (increase(kube_pod_container_status_restarts_total{{{APP}}}[10m])) > 2.5',
              '0s', 'warning', 'The app keeps restarting', 'app-down'),
        alert('HisaabDatabaseQueue', 'sum by (namespace) (hisaab_db_connections{state="waiting"}) > 5', '2m', 'warning',
              '{{ $value }} requests wait for a database connection', 'answers-slow'),
        alert('HisaabNotMeasured', 'up{container="app"} == 0', '3m', 'warning',
              'Prometheus cannot read {{ $labels.pod }}: the other alerts are blind there', 'app-down'),
        # The two alerts about pods come from here, so somebody has to watch the watcher.
        alert('KubernetesNotMeasured', 'absent(kube_namespace_status_phase{namespace="monitoring",phase="Active"})', '3m', 'warning',
              'kube-state-metrics does not answer: nobody would notice an app that is down', 'app-down'),
    ]
    rules = {
        'apiVersion': 'monitoring.coreos.com/v1', 'kind': 'PrometheusRule', 'metadata': {'name': 'hisaab-bolo'},
        'spec': {'groups': [{'name': 'hisaab-goals', 'rules': records}, {'name': 'hisaab-alerts', 'rules': burning + causes}]},
    }
    out = pathlib.Path(__file__).parent.parent / 'app' / 'alerts.json'
    out.write_text(json.dumps(rules, indent=2, ensure_ascii=False) + '\n')


main()
