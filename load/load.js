// Visitors for scripts/load.py and scripts/break.py. Four of five requests read a khata, one saves
// a new worker. At the end it counts what is really in the database: an answer "saved" is a promise.
import http from 'k6/http';
import exec from 'k6/execution';
import { Counter, Gauge } from 'k6/metrics';

const APP = 'http://hisaab-bolo';
const STEPS = __ENV.STEPS.split(',').map(Number); // requests per second, one step after the other
const SECONDS = Number(__ENV.SECONDS); // length of a step
const BOOKS = 40;

const saved = new Counter('saved');
const found = new Counter('found');
const failedAt = new Gauge('failed_at'); // its lowest and highest value: the first and last failure

const each = (make) => Object.fromEntries(STEPS.map((rate, i) => make(`step${i}`, rate, i)));
export const options = {
  scenarios: each((name, rate, i) => [name, {
    executor: 'constant-arrival-rate', rate, duration: `${SECONDS}s`, startTime: `${i * SECONDS}s`,
    preAllocatedVUs: Math.min(20 + rate, 300), maxVUs: 400, gracefulStop: '5s',
  }]),
  // Goals that are always reached: k6 reports the numbers of one step only if a threshold names it.
  thresholds: Object.assign({}, ...STEPS.map((_, i) => ({
    [`http_req_duration{scenario:step${i}}`]: ['p(95)>=0'],
    [`http_req_failed{scenario:step${i}}`]: ['rate>=0'],
    [`http_reqs{scenario:step${i}}`]: ['count>=0'],
  }))),
  summaryTrendStats: ['med', 'p(95)', 'p(99)', 'max'],
  setupTimeout: '20s',
  teardownTimeout: '40s',
};

const params = (book) => ({ headers: { 'content-type': 'application/json', 'x-book': book }, timeout: '10s' });
const hex = () => Array.from({ length: 16 }, () => Math.floor(Math.random() * 16).toString(16)).join('');

export const setup = () => Array.from({ length: BOOKS }, () => `k_${hex()}`);

export default function visit(books) {
  const book = books[__VU % BOOKS];
  const saves = exec.scenario.iterationInTest % 5 === 0;
  const answer = saves
    ? http.post(`${APP}/api/workers`, JSON.stringify({ name: `W${__VU}-${__ITER}`, rate: 500 }), params(book))
    : http.get(`${APP}/api/state`, params(book));
  if (answer.status !== 200) failedAt.add(Date.now());
  else if (saves) saved.add(1);
}

export function teardown(books) {
  for (const book of books) {
    const answer = http.get(`${APP}/api/state`, params(book));
    if (answer.status === 200) found.add(answer.json('workers').length);
  }
}

export function handleSummary({ metrics }) {
  const value = (name, key) => metrics[name]?.values[key] ?? 0;
  const steps = STEPS.map((rate, i) => {
    const of = (name, key) => value(`${name}{scenario:step${i}}`, key);
    return {
      rate, requests: of('http_reqs', 'count'), failed: Math.round(of('http_req_failed', 'rate') * of('http_reqs', 'count')),
      p95: of('http_req_duration', 'p(95)'), p99: of('http_req_duration', 'p(99)'),
    };
  });
  const result = {
    steps, saved: value('saved', 'count'), found: value('found', 'count'), notSent: value('dropped_iterations', 'count'),
    firstFailure: value('failed_at', 'min'), lastFailure: value('failed_at', 'max'),
  };
  return { stdout: `RESULT ${JSON.stringify(result)}\n` };
}
