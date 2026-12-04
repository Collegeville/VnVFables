// VnVFables: verification and validation, can you trust what the code produced? Built on
// FablesCore: this file supplies the settings, the drawing of each object (a scenario, code with
// its tests, a table of results or a repo history) and the checker. Every answer was computed by
// tools/scenarios.py, which runs the code behind each puzzle; none was written by hand.

(function () {
  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v == null || v === false) continue;
      if (k === 'class') node.className = v;
      else if (k === 'onclick') node.addEventListener('click', v);
      else if (k === 'disabled') node.disabled = true;
      else node.setAttribute(k, v);
    }
    for (const c of children.flat()) if (c != null && c !== false) node.append(c);
    return node;
  }

  // ---------- the object each question is about

  const codeBlock = (lines) => el('pre', { class: 'vv-code', tabindex: '0', 'aria-label': 'The code' }, lines.join('\n'));

  function testList(tests) {
    return el('div', { class: 'vv-tests' },
      el('p', { class: 'vv-tests-head' }, 'The tests'),
      el('ul', {}, tests.map((t) => {
        const m = /^([A-D])\. (.*)$/.exec(t);
        return el('li', {}, el('span', { class: 'vv-letter' }, m ? m[1] : ''), el('span', {}, m ? m[2] : t));
      })));
  }

  function dataTable(table) {
    return el('div', { class: 'vv-table-wrap', tabindex: '0' },
      el('table', { class: 'vv-table' },
        el('thead', {}, el('tr', {}, table.head.map((h) => el('th', { scope: 'col' }, h)))),
        el('tbody', {}, table.rows.map((row) => el('tr', {}, row.map((v) => el('td', {}, v)))))));
  }

  function contextFor(puzzle) {
    const c = puzzle.context;
    const out = [el('p', { class: 'vv-title' }, c.title)];
    if (c.lines) out.push(codeBlock(c.lines));
    if (c.tests) out.push(testList(c.tests));
    if (c.table) out.push(dataTable(c.table));
    if (c.note) out.push(el('p', { class: 'vv-note' }, c.note));
    return out;
  }

  // ---------- the choices

  function choiceButton(i, puzzle, play, content, label, extra = '') {
    const tried = play.answers.includes(i);
    const reveal = play.done && i === puzzle.answer;
    return el('li', {}, el('button', {
      type: 'button',
      class: `vv-option${extra}${reveal ? ' is-answer' : tried ? ' tried' : ''}`,
      disabled: play.done || tried,
      'aria-label': `${label}${reveal ? ', the answer' : tried ? ', already tried' : ''}`,
      onclick: () => play.submit(i),
    }, content));
  }

  function choicesFor(puzzle, play) {
    const k = puzzle.kind;
    const items = puzzle.choices.map((c, i) => (k === 'line'
      ? choiceButton(i, puzzle, play, el('code', {}, c.code), `Line: ${c.code}`, ' vv-line')
      : choiceButton(i, puzzle, play, el('span', {}, c.label), c.label)));
    const layout = k === 'pair' || k === 'yesno' ? ' vv-pair' : k === 'line' ? ' vv-lines' : '';
    return el('ul', { class: `vv-options${layout}`, 'aria-label': 'Choices' }, items);
  }

  const NOTICE = 'The puzzles and their answers are open content, and you are welcome to browse them; reading ahead will spoil your own fun. Because the answers are public, use puzzle results for grading with caution.';

  Fables.start({
    game: {
      id: 'vnvfables',
      name: 'VnVFables',
      tagline: 'Verification and validation: can you trust what the code produced?',
      icon: 'icons/icon.svg',
      color: '#a21caf',
      colorDark: '#f0abfc',
      year: 2026,
      maxAttempts: 2,
      url: 'https://collegeville.github.io/VnVFables/',
      feedbackUrl: 'https://github.com/Collegeville/VnVFables/issues/new?title=Puzzle%20{id}%20({serial})', // problem reports, from every puzzle
      version: window.VNVFABLES_BANK.version, // stamped by the publish; none when opened from disk
      levelLabels: { 1: 'Monday', 2: 'Tuesday', 3: 'Wednesday', 4: 'Thursday', 5: 'Friday', 6: 'Saturday', 7: 'Sunday capstone' },
      conceptLabels: {
        vv: 'Verification or validation?',
        reproducibility: 'Reproducibility',
        tests: 'Which test catches it?',
        order: 'Order of accuracy',
        validation: 'Validation',
        provenance: 'Provenance',
        capstone: 'Capstones',
      },
      help: `
        <h2>How to play</h2>
        <p>Each day brings one object, a scenario, a short piece of code with its tests, a table of results, or a repository history, and three questions about it, answered in turn. Every answer is a tap, with two tries per question.</p>
        <ul>
          <li><strong>Verification:</strong> did we solve the equations right? Tests, convergence studies, manufactured solutions.</li>
          <li><strong>Validation:</strong> did we solve the right equations? Comparison with measurements, and the range where a model holds.</li>
          <li><strong>Reproducibility and provenance:</strong> can the result be regenerated, and does it say where it came from?</li>
        </ul>
        <p>The week climbs: Monday, verification or validation? (no math); Tuesday, reproducibility; Wednesday, which test catches the bug; Thursday, order of accuracy; Friday, validation; Saturday, provenance; and a Sunday capstone that mixes them.</p>
        <p><strong>How things are measured.</strong> Every error says whether it is relative or absolute; a maximum error is over the grid points. The observed order of accuracy is log₂ of the ratio of errors as the step h is halved. Questions about differences between numbers name the floating-point format (float32 or float64).</p>
        <p>Nothing is asserted: every answer and every number in an explanation was computed by running the code behind the puzzle. When a puzzle compares a model with “measurements”, those are synthetic, from a fuller model computed to high accuracy, and the puzzle says so.</p>
        <p>${NOTICE}</p>`,
      about: `
        <h2>Why these puzzles</h2>
        <p>VnVFables is a daily puzzle about trusting research software: the code scientists use to get results. Verification asks whether the code solves its equations right. Validation asks whether those are the right equations. Reproducibility and provenance ask whether a result can be made again, and whether it says where it came from.</p>
        <h2>Why now</h2>
        <p>AI now writes research code and produces results faster than anyone can check them by hand. The bottleneck is no longer producing output; it is building trust in it, efficiently and effectively. These puzzles are a daily gym for that judgment.</p>
        <p>Verification can clear the code. Only validation can clear the model.</p>
        <h2>What you'll practice</h2>
        <ol>
          <li><strong>Telling verification from validation,</strong> and a bug from a limit of the model.</li>
          <li><strong>Reproducibility:</strong> why two honest runs differ, and whether that is a bug.</li>
          <li><strong>Testing:</strong> which test catches a bug, and why the others let it through.</li>
          <li><strong>Order of accuracy:</strong> reading a convergence study, and spotting a bad test problem.</li>
          <li><strong>Validation:</strong> where a verified model stops matching reality.</li>
          <li><strong>Provenance:</strong> which commit made a figure, and whether it can be made again.</li>
        </ol>
        <h2>Open answers</h2>
        <p>${NOTICE}</p>`,
    },

    bank: window.VNVFABLES_BANK,
    conceptOf: (p, day) => p.concept ?? day?.concepts?.[0] ?? null,

    render(puzzle, area, play) {
      area.append(...contextFor(puzzle), el('p', { class: 'vv-prompt' }, puzzle.prompt), choicesFor(puzzle, play));
    },

    check(puzzle, answer) {
      return answer === puzzle.answer ? { correct: true, mark: 'hit' } : { correct: false, mark: 'miss' };
    },
  });
})();
