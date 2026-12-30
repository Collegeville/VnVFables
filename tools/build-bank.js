#!/usr/bin/env node
// Builds the VnVFables puzzle bank: node tools/build-bank.js
//
// Daily puzzles start on Friday 2026-12-04 with a Friday-to-Sunday launch week, then run 13 full
// weeks from Monday 2026-12-07. Every daily puzzle is one object
// (a scenario, a short piece of code with its tests, a table of results, or a repo history) with
// three questions about it, answered in turn. The week climbs:
//   Monday     verification or validation?      Thursday  order of accuracy
//   Tuesday    reproducibility                  Friday    validation: a model's range
//   Wednesday  which test catches it?           Saturday  provenance
//   Sunday     a capstone: verified, but valid?
// Week 1 is the handoff's seed week, ported from its prototype with every assert kept.
// Unlimited serves each question of five more objects per theme on its own.
//
// Nothing is asserted by hand. tools/scenarios.py runs the code behind every puzzle and computes
// every answer and every number in an explanation, and drops any draw whose answer is not clear.
// This file lays the puzzles out, numbers them, and checks the clarity rules (clarityProblems);
// the build stops if any puzzle breaks one.

'use strict';
const { execFileSync } = require('node:child_process');
const { readFileSync, writeFileSync } = require('node:fs');
const { join } = require('node:path');
const Fables = require('../fables-core/fables.js');

const SEED = 'vnvfables-v1';
const FIRST_DAY = '2026-12-04'; // launch day, a Friday: the launch week is Friday to Sunday
const FIRST_MONDAY = '2026-12-07'; // full weeks start here
const WEEKS = 13;
const UNLIMITED_OBJECTS = 5; // per theme, three questions each
const ROOT = join(__dirname, '..');
const THEMES = ['vv', 'reproducibility', 'tests', 'order', 'validation', 'provenance', 'capstone'];
const WEEK1 = ['w1_monday', 'w1_tuesday', 'w1_wednesday', 'w1_thursday', 'w1_friday', 'w1_saturday', 'w1_sunday'];
const LABELS = ['Classify', 'Reproducibility', 'Tests', 'Order', 'Validation', 'Provenance', 'Capstone'];
const CONCEPT_LABELS = {
  vv: 'Verification or validation?',
  reproducibility: 'Reproducibility',
  tests: 'Which test catches it?',
  order: 'Order of accuracy',
  validation: 'Validation',
  provenance: 'Provenance',
  capstone: 'Capstones',
};
const LEVEL_LABELS = { 1: 'Monday', 2: 'Tuesday', 3: 'Wednesday', 4: 'Thursday', 5: 'Friday', 6: 'Saturday', 7: 'Sunday capstone' };

function compute(request) {
  const out = execFileSync('python3', ['-I', join(__dirname, 'scenarios.py')], { input: JSON.stringify(request), maxBuffer: 1 << 28, cwd: __dirname });
  return JSON.parse(out);
}

// ---------- the clarity rules (spec section 5; ScaleFables issues #5 and #24)
// Each returns a list of problems. `ctx` is the puzzle's object as the player sees it.
const contextText = (ctx) => [ctx.title, ctx.note, ...(ctx.lines ?? []), ...(ctx.tests ?? []), ...(ctx.table?.head ?? [])].filter(Boolean).join('\n');
const SYMBOL = /(?<![\p{L}\p{N}_'’.])(dt|N₀|[b-zB-HJ-Zθ])(?![\p{L}\p{N}_'’(])/gu;
const REPEATED_WORD = /(?<![\p{L}\p{N}_'’])(\p{L}{2,})\s+\1(?![\p{L}\p{N}_'’])/giu;
function clarityProblems(q, ctx) {
  const problems = [];
  const prompt = q.prompt;
  const context = contextText(ctx);
  const all = `${context}\n${prompt}`;
  // Floating-point format named on any question about digits or differences between numbers.
  const numeric = q.label !== 'Classify'; // Monday's statements are words, not numbers to judge
  if (numeric && /\bdifference\b|\bdigits\b/.test(prompt) && !/float32|float64/.test(all)) problems.push('no floating-point format named');
  // "Error" says relative or absolute, and a table of errors over a grid says which norm.
  if (numeric && /\berror\b/i.test(prompt) && !/relative|absolute|abs error/i.test(all)) problems.push('an error that is not said to be relative or absolute');
  if (ctx.table && /max abs error/.test(ctx.table.head.join()) && !/maximum absolute error/.test(ctx.title)) problems.push('a max-norm error not named in words');
  // Assumptions are stated in the object text.
  if (q.label === 'Provenance' && !/clean checkout/.test(ctx.title)) problems.push('provenance without the clean-checkout assumption');
  if (q.label === 'Order' && !/claims/.test(ctx.title)) problems.push('an order question without the claimed order');
  if (['Validation', 'Capstone'].includes(q.label) && /measure|lab/.test(all) && !/synthetic/.test(ctx.note ?? '')) problems.push('measurements not labeled synthetic');
  // Enough information on screen (issue #1): a question that compares a model with measurements
  // shows the measurements, as a table column or as a number in the question itself.
  const comparesToData = ['Validation', 'Capstone'].includes(q.label) && /\bmeasure(d|ment|ments|s)?\b|\blab\b/.test(prompt);
  const showsData = (ctx.table?.head ?? []).some((h) => /measured/i.test(h)) || /\bmeasure[sd]?\s+(about\s+)?[−-]?\d/.test(prompt);
  if (comparesToData && !showsData) problems.push('a comparison with measurements that shows no measurements');
  // No symbol in a question without being defined in the object.
  const tokens = new Set((context.match(SYMBOL) ?? []));
  for (const sym of prompt.match(SYMBOL) ?? []) if (!tokens.has(sym)) problems.push(`the symbol ${sym} is not defined`);
  // Exponents are superscripts outside code.
  const words = [prompt, q.explanation, ...q.choices.map((c) => c.label ?? '')].join('\n').replace(/\b[0-9a-f]{7}\b/g, ''); // commit hashes are not numbers
  if (/\d(\.\d+)?e[+-]?\d/.test(words)) problems.push('an exponent written as e-notation outside code');
  // No word twice in a row, in the object, the question, the choices or the explanation (issue #21).
  // Code is left out: only the words a player reads as a sentence count.
  const prose = [ctx.title, ctx.note, ...(ctx.tests ?? []), prompt, q.explanation, q.moral, ...q.choices.map((c) => c.label)].filter(Boolean);
  for (const text of prose) for (const m of text.matchAll(REPEATED_WORD)) problems.push(`the repeated word "${m[0]}"`);
  if (!LABELS.includes(q.label)) problems.push(`unknown label ${q.label}`);
  return problems;
}

function checkClarity(questions) {
  const bad = [];
  for (const q of questions) for (const p of clarityProblems(q, q.context)) bad.push(`${q.id ?? '?'}: ${p} (${q.prompt})`);
  if (bad.length) throw new Error(`Clarity rules broken:\n${bad.join('\n')}`);
}

// ---------- difficulty: the level dominates, so Monday to Saturday always climb
const LEVEL_SCORE = { 1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 7: 8 };
function difficultyOf(p) {
  const inputs = { level: LEVEL_SCORE[p.level], questions: p.parts.length, size: Math.min(9, (p.context.lines?.length ?? 0) + (p.context.table?.rows.length ?? 0)) };
  return { difficultyInputs: inputs, difficulty: Fables.difficultyScore(inputs, { level: 1, questions: 0.1, size: 0.02 }) };
}

function build() {
  // The launch week: the seed week's Friday, Saturday and Sunday. The seed week's Monday to
  // Thursday open the first full week, whose Friday to Sunday are new.
  const LAUNCH = [4, 5, 6];
  const days = LAUNCH.map((i) => ({ theme: THEMES[i], seed: `${SEED}:launch:${THEMES[i]}`, pick: WEEK1[i] }));
  for (let w = 0; w < WEEKS; w++) {
    THEMES.forEach((theme, i) => days.push({ theme, seed: `${SEED}:w${w}:${theme}`, variant: w + 1, ...(w === 0 && !LAUNCH.includes(i) && { pick: WEEK1[i] }) }));
  }
  const unlimited = [];
  for (let k = 0; k < UNLIMITED_OBJECTS; k++) for (const theme of THEMES) unlimited.push({ theme, seed: `${SEED}:u${k}:${theme}`, variant: WEEKS + k });
  const got = compute({ days, unlimited });

  const daily = [];
  got.days.slice(0, LAUNCH.length).forEach((p, i) => daily.push({ ...p, ...difficultyOf(p), capstone: p.level === 7, date: Fables.addDays(FIRST_DAY, i) }));
  const full = got.days.slice(LAUNCH.length);
  for (let w = 0; w < WEEKS; w++) {
    const week = full.slice(w * 7, w * 7 + 7).map((p) => ({ ...p, ...difficultyOf(p), capstone: p.level === 7 }));
    for (const day of Fables.planWeek(week, Fables.addDays(FIRST_MONDAY, 7 * w))) daily.push(day);
  }
  const numberedDaily = Fables.assignSerials(daily).map((d) => {
    const id = `vnv-d-${String(d.serial).padStart(4, '0')}`;
    // A day's shared context may say which part holds what (partsNote, VnVFables issue #4).
    const context = d.partsNote ? { ...d.context, title: `${d.context.title} ${d.partsNote}` } : d.context;
    const parts = d.parts.map((q, k) => {
      const { solo, lead, ...rest } = q;
      return { id: `${id}${'abc'[k]}`, context, maxAttempts: 2, ...rest, ...(k === d.parts.length - 1 && { moral: d.moral }) };
    });
    return { id, serial: d.serial, date: d.date, level: d.level === 7 ? 'capstone' : d.level, capstone: d.capstone, concepts: [d.concept], difficulty: d.difficulty, difficultyInputs: d.difficultyInputs, seed: d.seed, parts };
  });

  const singles = [];
  for (const p of got.unlimited) {
    for (const q of p.parts) {
      if (q.solo === false) continue;
      // Shown alone, a part says what it holds (its lead) instead of the day's partsNote.
      const { solo, lead, ...rest } = q;
      const context = lead ? { ...p.context, title: `${p.context.title} ${lead}` } : p.context;
      singles.push({ concept: p.concept, level: p.level, difficulty: p.level, context, ...rest, moral: p.moral, seed: p.seed });
    }
  }
  singles.sort((a, b) => THEMES.indexOf(a.concept) - THEMES.indexOf(b.concept));
  const numberedUnlimited = Fables.assignSerials(singles).map((p) => ({ id: `vnv-u-${String(p.serial).padStart(4, '0')}`, maxAttempts: 2, ...p }));

  checkClarity([...numberedDaily.flatMap((d) => d.parts), ...numberedUnlimited]);

  const bank = { game: 'VnVFables', seed: SEED, generator: 'build-bank.js v1', firstDay: FIRST_DAY, daily: numberedDaily, unlimited: numberedUnlimited };
  // Puzzle versions: compared with the bank being replaced, a puzzle whose content changed goes up one.
  const versioned = Fables.versionPuzzles(bank, committedBank());
  Fables.assertBank(versioned);
  return versioned;
}

// The bank in puzzles/bank.js now, or null before the first build.
function committedBank() {
  try {
    const sandbox = {};
    new Function('window', readFileSync(join(ROOT, 'puzzles', 'bank.js'), 'utf8'))(sandbox);
    return sandbox.VNVFABLES_BANK ?? null;
  } catch {
    return null;
  }
}

module.exports = { build, compute, clarityProblems, committedBank, FIRST_DAY, FIRST_MONDAY, THEMES, CONCEPT_LABELS, LEVEL_LABELS };

if (require.main === module) {
  const bank = build();
  writeFileSync(join(ROOT, 'puzzles', 'bank.js'), `// Generated by tools/build-bank.js. Do not edit by hand.\nwindow.VNVFABLES_BANK = ${JSON.stringify(bank, null, 1)};\n`);
  const qs = bank.daily.flatMap((d) => d.parts);
  console.log(`Wrote ${bank.daily.length} daily puzzles (${qs.length} questions, ${bank.daily[0].date} to ${bank.daily.at(-1).date}) and ${bank.unlimited.length} Unlimited.`);
}
