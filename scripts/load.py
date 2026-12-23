#!/usr/bin/env python3
"""How much traffic can the app take and still keep its goals?  scripts/load.py   (about 90 seconds)

Raises the traffic on hisaab-local step by step and shows where the goals break: 95% of answers
within 0.3 s, and fewer than 0.5% failed. The numbers are those of this computer, which also
carries the cluster, the database and the load generator.
"""
import sys

import traffic

STEPS = [100, 200, 400, 600, 800, 1000]  # requests per second
SECONDS = 12

traffic.start(STEPS, SECONDS)
result = traffic.result(len(STEPS) * SECONDS + 90)

best = 0
broken = False
print('asked/s  answered/s  failed  95% within  99% within')
for step in result['steps']:
    answered = step['requests'] / SECONDS
    # Not reaching the asked rate means a queue that only grows.
    kept = step['requests'] and step['p95'] <= 300 and step['failed'] < 0.005 * step['requests'] and answered > 0.95 * step['rate']
    broken = broken or not kept
    if not broken:
        best = step['rate']
    print(f'{step["rate"]:7}  {answered:10.0f}  {step["failed"]:6}  {step["p95"]:7.0f} ms  {step["p99"]:7.0f} ms  {"" if kept else "goal missed"}')
print(f'\nKeeps its goals up to {best} requests per second')
print(f'Saved {result["saved"]:.0f} entries, {result["found"]:.0f} are in the database')
sys.exit(not best or result['found'] < result['saved'])
