#!/usr/bin/env python3
"""Writes app/dashboard.json. Change this file, not the JSON: hundreds of lines hide a mistake well."""
import json
import pathlib

NS = 'namespace="$namespace"'
# What visitors ask for. Kubernetes asks for the health check every few seconds, and that
# would make a bad day look good.
USERS = NS + ',route!="/api/health"'
FAILED = USERS + ',code=~"5.."'
COUNT = 'http_request_duration_seconds_count'
BUCKET = 'http_request_duration_seconds_bucket'


def rate(metric, labels):
    return f'rate({metric}{{{labels}}}[$__rate_interval])'


def slowest(share, by=''):
    return f'histogram_quantile({share}, sum by (le{by}) ({rate(BUCKET, USERS)}))'


# title, unit, width, [(query, legend)], what it tells
PANELS = [
    ('Requests per second', 'reqps', 8, [(f'sum by (code) ({rate(COUNT, USERS)})', '{{code}}')],
     'By answer code. 5xx is our fault, 4xx the sender\'s, 499 a visitor who left early.'),
    ('Failed requests', 'percentunit', 8, [
        (f'(sum({rate(COUNT, FAILED)}) or vector(0)) / sum({rate(COUNT, USERS)})', 'failed')],
     'Share of 5xx answers. Health checks are left out.'),
    ('Answer time', 's', 8, [(slowest(0.5), 'half are faster'), (slowest(0.95), '95% are faster'), (slowest(0.99), '99% are faster')],
     'An average would hide the slow ones.'),
    ('Slowest routes (95%)', 's', 12, [(f'topk(5, {slowest(0.95, ", route")} > 0)', '{{route}}')], 'Only routes that were used.'),
    ('Requests per copy', 'reqps', 12, [(f'sum by (pod) ({rate(COUNT, USERS)})', '{{pod}}')],
     'Every copy should get about the same.'),
    ('Memory per copy', 'bytes', 8, [(f'process_resident_memory_bytes{{{NS}}}', '{{pod}}')], 'The limit is 256 MB.'),
    ('Event loop delay (99%)', 's', 8, [(f'nodejs_eventloop_lag_p99_seconds{{{NS}}}', '{{pod}}')],
     'Above 0.1 s Node is too busy to answer: time for more copies.'),
    ('Requests waiting for the database', 'short', 8, [
        (f'sum by (pod) (hisaab_db_connections{{{NS},state="waiting"}})', '{{pod}}')], 'Should be 0.'),
    ('Open screens', 'short', 12, [(f'sum(hisaab_open_screens{{{NS}}})', 'screens')], ''),
    ('Restarts in the last hour', 'short', 12, [
        (f'sum by (pod) (increase(kube_pod_container_status_restarts_total{{{NS},container="app"}}[1h]))', '{{pod}}')], ''),
]


def main():
    panels, x, y = [], 0, 0
    for i, (title, unit, width, queries, text) in enumerate(PANELS, 1):
        if x + width > 24:
            x, y = 0, y + 8
        panels.append({
            'id': i, 'type': 'timeseries', 'title': title, 'description': text,
            'gridPos': {'x': x, 'y': y, 'w': width, 'h': 8},
            'datasource': {'type': 'prometheus', 'uid': 'prometheus'},
            'fieldConfig': {'defaults': {'unit': unit, 'min': 0}, 'overrides': []},
            'options': {'legend': {'displayMode': 'list', 'placement': 'bottom'}, 'tooltip': {'mode': 'multi'}},
            'targets': [{'refId': chr(65 + n), 'expr': q, 'legendFormat': legend} for n, (q, legend) in enumerate(queries)],
        })
        x += width
    panels.append({
        'id': len(panels) + 1, 'type': 'logs', 'title': 'Errors and warnings in the logs', 'description': 'Of the app and its database.',
        'gridPos': {'x': 0, 'y': y + 8, 'w': 24, 'h': 9},
        'datasource': {'type': 'loki', 'uid': 'loki'},
        'options': {'showTime': True, 'wrapLogMessage': True, 'sortOrder': 'Descending'},
        'targets': [{'refId': 'A', 'expr': '{namespace="$namespace"} |~ "(?i)error|fail|dropped|fatal|not reachable"'}],
    })
    dashboard = {
        'uid': 'hisaab', 'title': 'hisaab-bolo', 'schemaVersion': 39, 'refresh': '15s', 'editable': False,
        'time': {'from': 'now-30m', 'to': 'now'},
        'templating': {'list': [{
            'name': 'namespace', 'label': 'Environment', 'type': 'query', 'refresh': 2,
            'datasource': {'type': 'prometheus', 'uid': 'prometheus'},
            'query': {'query': 'label_values(hisaab_open_screens, namespace)', 'refId': 'namespace'},
        }]},
        'panels': panels,
    }
    out = pathlib.Path(__file__).parent.parent / 'app' / 'dashboard.json'
    out.write_text(json.dumps(dashboard, indent=2) + '\n')


main()
