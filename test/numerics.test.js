'use strict';
// The arithmetic every answer depends on: float32 rounding, the exact pendulum period, the
// convergence orders of textbook methods, and how numbers are written.
const test = require('node:test');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const { join } = require('node:path');

const r = JSON.parse(execFileSync('python3', ['-I', join(__dirname, 'numerics_check.py')], { encoding: 'utf8' }));

test('float32 rounding is round to nearest, ties to even, and sums drift as they should', () => {
  for (const k of ['f32_tie', 'f32_exact', 'f32_third', 'f32_drift', 'f64_close']) assert.equal(r[k], true, k);
  assert.deepEqual(r.split, [3, 3, 2, 2], 'shares like NumPy’s array_split');
});

test('the exact pendulum period, from the arithmetic-geometric mean', () => {
  assert.ok(Math.abs(r.pend90 - 1.1803405990160962) < 1e-13, String(r.pend90));
  assert.ok(Math.abs(r.pend_small - 1) < 1e-10);
});

test('textbook methods show their textbook orders', () => {
  for (const [k, p] of [['euler_order', 1], ['rk4_order', 4], ['simpson_order', 4], ['poisson_order', 2]]) {
    for (const o of r[k]) assert.ok(Math.abs(o - p) < 0.1, `${k}: ${r[k]}`);
  }
  assert.equal(r.bisect, true);
});

test('numbers are written with superscript exponents', () => {
  assert.deepEqual(r.sci, ['2.1 × 10⁻⁵', '0.0354', '1.2 × 10⁵']);
});
