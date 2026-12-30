'use strict';
// The bank: rebuilt from scratch it is exactly the committed file (and the build reruns every
// assert in tools/scenarios.py); it follows the weekly ramp; every question passes the clarity
// rules; week 1 gives the prototype's answers; the first edition never changes; and the published
// site holds only daily puzzles through today.
const test = require('node:test');
const assert = require('node:assert/strict');
const { readFileSync, mkdtempSync, rmSync } = require('node:fs');
const { join } = require('node:path');
const { tmpdir } = require('node:os');
const Fables = require('../fables-core/fables.js');
const { build, clarityProblems, FIRST_DAY, FIRST_MONDAY } = require('../tools/build-bank.js');
const { buildSite, loadBank } = require('../tools/build-site.js');

// A version is metadata, not content: pins of published puzzles leave it out.
const unversioned = (list) => list.map(({ puzzleVersion, ...p }) => p);
const committed = loadBank();
const questions = () => [...committed.daily.flatMap((d) => d.parts), ...committed.unlimited];
const THEME_BY_WEEKDAY = ['capstone', 'vv', 'reproducibility', 'tests', 'order', 'validation', 'provenance'];
const SUP = '⁻⁰¹²³⁴⁵⁶⁷⁸⁹';
const powerOf = (label) => {
  const m = /^10([⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+)$/.exec(label ?? '');
  return m ? Number(m[1].replace(/./g, (c) => '-0123456789'[SUP.indexOf(c)])) : null;
};

test('the committed bank is exactly what the builder makes', () => {
  assert.deepEqual(committed, JSON.parse(JSON.stringify(build())));
});

// Everything published in the first edition must stay exactly as it was, IDs and numbers included.
// A deliberate correction re-pins it (and bumps that puzzle's puzzleVersion); new weeks never may.
test('the first edition never changes', () => {
  const v1 = JSON.parse(readFileSync(join(__dirname, 'fixtures', 'bank-v1.json'), 'utf8'));
  assert.deepEqual(unversioned(committed.daily.slice(0, v1.daily.length)), v1.daily);
  assert.deepEqual(unversioned(committed.unlimited.slice(0, v1.unlimited.length)), v1.unlimited);
});

test('a Friday-to-Sunday launch week, then 13 weeks that climb, each day on its theme, with a Sunday capstone', () => {
  assert.deepEqual(Fables.validateBank(committed), { ok: true, errors: [] });
  assert.equal(committed.firstDay, FIRST_DAY);
  assert.equal(committed.daily[0].date, '2026-12-04');
  assert.equal(Fables.weekday(committed.daily[0].date), 5, 'launch day is a Friday');
  assert.equal(committed.daily[3].date, FIRST_MONDAY);
  assert.equal(Fables.weekday(committed.daily[3].date), 1, 'full weeks start on a Monday');
  assert.equal(committed.daily.length, 3 + 13 * 7);
  committed.daily.forEach((d, i) => assert.equal(d.date, Fables.addDays(FIRST_DAY, i), `${d.id}: the days run without a gap`));
  // No object appears twice: every day's object and first question differ from every other day's.
  const objects = committed.daily.map((d) => JSON.stringify([d.parts[0].context, d.parts[0].prompt]));
  assert.equal(new Set(objects).size, objects.length, 'an object repeats');
  for (const day of committed.daily) {
    assert.deepEqual(day.concepts, [THEME_BY_WEEKDAY[Fables.weekday(day.date)]], day.id);
    assert.equal(day.capstone, Fables.weekday(day.date) === 0, day.id);
    assert.equal(day.parts.length, 3, day.id);
    assert.ok(day.parts.at(-1).moral, `${day.id} has no moral`);
    for (const q of day.parts) assert.equal(q.maxAttempts, 2, q.id);
  }
});

test('at least 100 Unlimited questions, from every theme', () => {
  assert.ok(committed.unlimited.length >= 100, String(committed.unlimited.length));
  const themes = new Set(committed.unlimited.map((q) => q.concept));
  for (const t of THEME_BY_WEEKDAY) assert.ok(themes.has(t), t);
});

test('every question passes the clarity rules', () => {
  for (const q of questions()) assert.deepEqual(clarityProblems(q, q.context), [], q.id);
});

test('the clarity rules catch what they should', () => {
  const ctx = { title: 'A code solves y′ = −y in steps of size h and claims order 2.' };
  const base = { label: 'Order', kind: 'pick', choices: [{ label: 'a' }], explanation: 'x' };
  const problems = (prompt, extra = {}, c = ctx) => clarityProblems({ ...base, ...extra, prompt }, c);
  assert.match(problems('About how big is the error?').join(), /not said to be relative or absolute/);
  assert.match(problems('About how big is the relative difference?', { label: 'Reproducibility' }).join(), /no floating-point format/);
  assert.match(problems('What is k?').join(), /symbol k is not defined/);
  assert.match(problems('Is 1e-8 small?').join(), /e-notation/);
  assert.match(problems('What is the order?', {}, { title: 'A table of errors.' }).join(), /without the claimed order/);
  assert.match(problems('Which commit?', { label: 'Provenance' }, { title: 'A history.' }).join(), /clean-checkout/);
  assert.match(problems('Does it match the measured period?', { label: 'Validation' }, { title: 'A pendulum code.' }).join(), /not labeled synthetic/);
  assert.match(problems('What changed?', {}, { title: 'claims', table: { head: ['h', 'max abs error'] } }).join(), /max-norm/);
  const pendulum = { title: 'A pendulum code.', note: 'synthetic' };
  assert.match(problems('Does it match the measured period to within 1%?', { label: 'Validation' }, pendulum).join(), /shows no measurements/);
  assert.deepEqual(problems('Does it match the measured period to within 1%?', { label: 'Validation' }, { ...pendulum, table: { head: ['Angle', 'Model (s)', 'Measured (s)'], rows: [] } }), []);
  assert.deepEqual(problems('The model reads 629 K but the lab measures 535 K. Why?', { label: 'Capstone' }, { title: 'A block cools toward 300 K.', note: 'synthetic' }), []);
  assert.match(problems('Why does the model miss the lab measurement?', { label: 'Capstone' }, { title: 'A block cools toward 300 K.', note: 'synthetic' }).join(), /shows no measurements/);
  assert.deepEqual(problems('Each time h is halved, does the absolute error shrink?'), []);
  assert.match(problems('Is it right?', {}, { title: 'It claims to take steps steps of size h.' }).join(), /repeated word "steps steps"/);
  assert.match(problems('Is the the order right?').join(), /repeated word "the the"/);
  assert.deepEqual(problems('What rules out commit 4e1a9c2?', { label: 'Provenance' }, { title: 'clean checkout' }), [], 'a commit hash is not e-notation');
});

test('every answer is well formed, and no two choices are the same', () => {
  for (const q of questions()) {
    assert.ok(Number.isInteger(q.answer) && q.answer >= 0 && q.answer < q.choices.length, q.id);
    const labels = q.choices.map((c) => c.label ?? c.code);
    assert.equal(new Set(labels).size, labels.length, `${q.id} has duplicate choices`);
    if (q.kind === 'yesno') assert.deepEqual(labels, ['Yes', 'No'], q.id);
    if (q.kind === 'line') assert.ok(q.choices.every((c) => c.code), q.id);
  }
});

test('powers of ten are at least 1000× apart', () => {
  let checked = 0;
  for (const q of questions()) {
    const es = q.choices.map((c) => powerOf(c.label));
    if (es.some((e) => e === null)) continue;
    es.sort((a, b) => a - b);
    for (let i = 1; i < es.length; i++) assert.ok(es[i] - es[i - 1] >= 3, `${q.id}: ${q.choices.map((c) => c.label)}`);
    checked++;
  }
  assert.ok(checked >= 25, `${checked} power-of-ten questions`);
});

test('every number in an explanation was computed, and says so', () => {
  for (const q of questions()) {
    const numeric = /\d\.\d|× 10|\d%/.test(q.explanation) || q.choices.some((c) => /\d/.test(c.label ?? ''));
    if (numeric && q.label !== 'Provenance' && q.label !== 'Classify') assert.match(q.explanation, /[Cc]omputed/, `${q.id}: ${q.explanation}`);
  }
});

test('daily code is at most 8 lines, every daily object fits a phone, and synthetic data says so', () => {
  for (const d of committed.daily) {
    const c = d.parts[0].context;
    assert.ok((c.lines?.length ?? 0) <= 8, `${d.id}: ${c.lines?.length} lines`);
    assert.ok((c.table?.head.length ?? 0) <= 4, `${d.id}: too many columns`);
    if (['validation', 'capstone'].includes(d.concepts[0])) assert.match(c.note, /synthetic/, d.id);
  }
});

test('week 1 gives the prototype’s answers, and its numbers wherever the computation is the same', () => {
  const proto = JSON.parse(readFileSync(join(__dirname, 'fixtures', 'prototype-week1.json'), 'utf8')).puzzles;
  // The seed week's Friday to Sunday launched the game; its Monday to Thursday open the first full week.
  const d = committed.daily;
  const week = [d[3], d[4], d[5], d[6], d[0], d[1], d[2]];
  proto.forEach((p, i) => {
    const day = week[i];
    assert.equal(Fables.weekday(day.date), [1, 2, 3, 4, 5, 6, 0][i], p.day);
    p.parts.forEach((pp, k) => {
      const q = day.parts[k];
      const label = (c) => c.label ?? c.code;
      assert.equal(label(q.choices[q.answer]), pp.choices[pp.answer], `${p.day} ${pp.label}`);
    });
  });
  const text = (i) => JSON.stringify(week[i]);
  // Wednesday, Thursday, Friday, Saturday and Sunday compute exactly what the prototype did.
  assert.match(text(2), /returns 0\.495050 instead of 0\.5/);
  assert.match(text(2), /0\.999001, an absolute error of 1\.0 × 10⁻³/);
  const rows = week[3].parts[0].context.table.rows.map((r) => Number(r[1].replace(' × 10', 'e').replace(/[⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+/, (s) => s.replace(/./g, (c) => '-0123456789'[SUP.indexOf(c)]))));
  assert.deepEqual(rows, proto[3].object.table.map((r) => Number(r.max_error)));
  assert.match(text(3), /1\.06, 1\.01, 1\.01/);
  // Friday measures from the measured period, as its question says (issue #1); the prototype measured
  // from the model's period, so it said 18.0% and 22.8°. The answers are the same.
  assert.match(text(4), /short by 0\.19%/);
  assert.match(text(4), /short by 15\.3%/);
  assert.match(text(4), /1% at 22\.9°/);
  assert.match(text(6), /94 K too hot/);
  // Tuesday draws its million numbers with Python's random module, not NumPy's, so the digits differ; the sizes do not.
  assert.match(text(1), /relative difference 1\.\d × 10⁻⁵/);
  assert.match(text(1), /relative difference \d\.\d × 10⁻¹⁴/);
});

test('no photos or portraits: the bank holds text, numbers and code only', () => {
  assert.ok(!/<img|\.png|\.jpe?g|portrait/i.test(JSON.stringify(committed)));
});

test('the published site holds only daily puzzles through today', () => {
  const out = mkdtempSync(join(tmpdir(), 'vnvfables-'));
  try {
    const r = buildSite(Fables.addDays(committed.firstDay, 9), out);
    assert.equal(r.daily, 10);
    assert.equal(r.unlimited, committed.unlimited.length);
    assert.ok(readFileSync(join(out, 'index.html'), 'utf8').includes('VnVFables'));
  } finally {
    rmSync(out, { recursive: true, force: true });
  }
});

test('the vendored core matches its VERSION', () => {
  assert.equal(Fables.VERSION, readFileSync(join(__dirname, '..', 'fables-core', 'VERSION'), 'utf8').trim());
});
