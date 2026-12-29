// k6 load test for the FraudShield scoring API - run by CI on every pull request against the real container.
//   docker run --rm -i --network host -e BASE_URL=http://127.0.0.1:8000 -e API_KEY=... grafana/k6 run - < loadtest/score_load.js
// Load: a constant 200 requests per second for 60 s (90% plain scoring, 10% with SHAP explanations) from one pod
// with one worker. The test FAILS unless p95 latency < 50 ms (the alerting objective), < 1% errors, > 99% checks.
import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://127.0.0.1:8000';
const KEY = __ENV.API_KEY || '';
const RATE = parseInt(__ENV.RATE || '200');
const COLS = Array.from({ length: 28 }, (_, i) => `V${i + 1}`);

export const options = {
  scenarios: {
    scoring: {
      executor: 'constant-arrival-rate',
      rate: RATE,
      timeUnit: '1s',
      duration: __ENV.DURATION || '60s',
      preAllocatedVUs: 50,
      maxVUs: 200,
    },
  },
  thresholds: {
    'http_req_duration{kind:plain}': ['p(95)<50'],
    'http_req_duration{kind:explain}': ['p(95)<50'],
    http_req_failed: ['rate<0.01'],
    checks: ['rate>0.99'],
  },
  summaryTrendStats: ['avg', 'p(50)', 'p(95)', 'p(99)', 'max'],
};

function transaction() {
  const f = {};
  for (const c of COLS) f[c] = Math.round((Math.random() * 4 - 2) * 1000) / 1000; // synthetic, no customer data
  f.Amount = Math.round(Math.random() * 30000) / 100;
  return f;
}

export default function () {
  const explain = Math.random() < 0.1;
  const res = http.post(`${BASE}/score`, JSON.stringify({ features: transaction(), explain }), {
    headers: { 'Content-Type': 'application/json', 'X-API-Key': KEY },
    tags: { kind: explain ? 'explain' : 'plain' },
  });
  check(res, {
    'status 200': (r) => r.status === 200,
    'decision FLAG/PASS': (r) => ['FLAG', 'PASS'].includes(r.json('decision')),
  });
}

export function handleSummary(data) {
  const m = data.metrics;
  const v = (name, stat) => (m[name] && m[name].values[stat] !== undefined ? m[name].values[stat] : null);
  const out = {
    rate_rps: RATE,
    requests: v('http_reqs', 'count'),
    achieved_rps: v('http_reqs', 'rate'),
    error_rate: v('http_req_failed', 'rate'),
    plain_p95_ms: v('http_req_duration{kind:plain}', 'p(95)'),
    plain_p99_ms: v('http_req_duration{kind:plain}', 'p(99)'),
    explain_p95_ms: v('http_req_duration{kind:explain}', 'p(95)'),
    all_p95_ms: v('http_req_duration', 'p(95)'),
  };
  return { stdout: JSON.stringify(out, null, 2) + '\n', 'loadtest-summary.json': JSON.stringify(out, null, 2) };
}
