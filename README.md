# VnVFables

Verification and validation: can you trust what the code produced? A daily puzzle on trusting research software, the code scientists use to get results. Part of the Fables family, built on [FablesCore](https://github.com/Collegeville/FablesCore).

AI now writes research code and produces results faster than anyone can check them by hand. The bottleneck is no longer producing output; it is building trust in it, efficiently and effectively. VnVFables is a daily gym for that judgment:

- **Verification:** did we solve the equations right? Tests, convergence studies, manufactured solutions.
- **Validation:** did we solve the right equations? Comparison with reality, and the range where a model holds.
- **Reproducibility and provenance:** can the result be regenerated, and does it say where it came from?

It covers both research software engineering (building the code well) and research software science (studying, with evidence, how research software is built and used), without needing either label.

**The name:** V&V is the field's usual shorthand for verification and validation. The repo, the page address and the on-screen title spell it VnVFables, with both V's capital.

> **Spoiler notice:** the puzzles and their answers are open content, and you're welcome to browse them. Reading ahead will spoil your own fun, so play first: [play VnVFables](https://collegeville.github.io/VnVFables/).

> **Grading:** because every answer is public, use puzzle results for grading with caution.

**Audience:** upper-division undergraduates, graduate students, research software engineers and practicing scientists. Monday puzzles need no programming; the week climbs from there.

## How it plays

As in EpsilonFables: one object per day (a scenario, a short piece of code with its tests, a table of results, or a repository history) with three questions about it, answered in turn (the core's a, b, c parts). Every answer is a tap, with two tries each, and every puzzle ends with a one-line moral, such as "A test only catches what its inputs can reveal and its tolerance can see."

| Answer type | Asks |
| --- | --- |
| Classify | Verification or validation? A bug in the code, or a limit of the model? |
| Pick a value | An order of accuracy, a power of ten, a percentage, an angle or a time, from 3 or 4 choices |
| Tap the line | The line of an AI-written function that has the bug (ScaleFables' pattern) |
| Pick the test | Which test fails and so catches the bug, or which new test would |
| Pick the commit | Which commit made a figure, and whether it can be made again |

## The weekly ramp

| Day | Theme | The object |
| --- | --- | --- |
| Monday | Verification or validation? | A team's code (heat in a rod, groundwater, a flood, a flu outbreak, a satellite's orbit and so on) and the checks they ran. No math. |
| Tuesday | Reproducibility | Two runs that differ: summation order across threads, an unrecorded random seed, an unpinned library, a compiler's fused multiply-add. How big is the difference, and is it a bug? |
| Wednesday | Which test catches it? | An AI-written function (trapezoid and midpoint rules, sample variance, a derivative, forward Euler, a vector norm, interpolation) with one bug and four tests. |
| Thursday | Order of accuracy | A convergence study (a Poisson solver with a manufactured solution, an ODE method, a quadrature rule, a finite difference). Verified, buggy, or a test problem the method solves exactly? |
| Friday | Validation | A verified model and a short table of its predictions next to synthetic "measurements": the small-angle pendulum, a fall without drag, exponential growth, the ideal gas law. Where does its range of validity end? |
| Saturday | Provenance | A figure's metadata stamp and a repository history. Which commit made it, and can it be regenerated bit for bit? |
| Sunday capstone | Verified, but valid? | A convergence study and a lab disagreement: is it the code, the step size, or the physics? |

## Nothing is asserted: everything is computed

`tools/scenarios.py` runs the actual code behind every puzzle and checks every claim with an assert; if a claim disagrees with the computation, the build stops. Explanations quote what was computed, for example "Computed: test B returns 0.495050 instead of 0.5."

- **The code shown is the code run:** each Wednesday function's source is executed as written (with a small stand-in for the few NumPy calls the trapezoid uses), and every test is run against it. Which test fails is decided by running the tests. The fixed line is proved by running every test again with it.
- **Observed order of accuracy** = log₂ of the error ratio as h halves, from real runs. A study is used only if every observed order is within 0.15 of a whole number. A "buggy" code's fixed version is run too, and must show the claimed order.
- **Reference values** come from exact formulas evaluated in 40-digit decimals (the pendulum's exact period, from the arithmetic-geometric mean), `math.fsum`, exact rational arithmetic (the fused multiply-add), or a high-accuracy RK4 run checked by halving its step; never from the code under test.
- **float32 is emulated exactly:** each sum of two float32 values is formed in float64 and rounded once to float32, which equals the correctly rounded float32 sum. With only the standard library, every machine gets the same answers.
- **Provenance answers** come from a small rule in code (made on or before the stamp's date, with a matching lockfile, data file or config), so the answer is unique, or "None of these commits" when nothing fits.
- **Synthetic measurements are labeled as synthetic.** A validation puzzle's "measurements" come from a fuller model computed to high accuracy (the exact pendulum, quadratic drag, logistic growth, the van der Waals equation, a block that also radiates), and the object text says so. No invented data is presented as a real experiment.

Choices are clear by construction: powers of ten are at least 1000× apart with the computed value at least a factor of 10 from any boundary; percentages are 10× apart with the value at least a factor of 2 from a boundary; a threshold's choices are at least 2.5× apart. A draw that misses a rule is dropped and drawn again, never fudged.

## Clarity rules

Enforced by `clarityProblems` in `tools/build-bank.js`, with tests:

- The floating-point format is named on any question about differences or digits.
- "Error" says relative or absolute, and a table of maximum errors names the norm in words ("the maximum absolute error at the grid points").
- Assumptions are stated in the object text: the clean checkout for provenance, the claimed order for a convergence study, synthetic measurements for validation and the capstones.
- No symbol appears in a question without being defined in the object.
- Exponents are superscripts (10⁻⁵), never `1e-5`, except inside code.
- No word appears twice in a row in anything the player reads as a sentence (issue #21).
- Enough information on screen: a question that compares a model with measurements shows the measurements, as a table column or a number in the question (issue #1). A validation table's rows bracket the crossing so that exactly one answer choice lies between them, and every check is redone on the rounded numbers the player sees.

## The bank

`node tools/build-bank.js` (about 5 seconds; it needs only Python 3's standard library) writes `puzzles/bank.js`: daily puzzles from launch day through 13 full weeks, and 105 Unlimited questions, three from each of five more objects per theme. The handoff asked for four weeks and about 60; the extra matches the family standards (13 weeks of runway and at least 100 Unlimited puzzles) and costs nothing, since every puzzle is generated and checked. No object appears twice. The game launched on Friday 2026-12-04, so its first week is that Friday, Saturday and the Sunday capstone; full weeks follow from Monday 2026-12-07.

**The seed week** is the handoff's week 1, ported from its prototype (`build_week1.py`, which used NumPy, SciPy and mpmath) with every assert kept. `test/fixtures/prototype-week1.json` holds the prototype's output, and a test checks that the ported puzzles give the same answers, and the same numbers wherever the computation is the same: Wednesday's 0.495050, Thursday's table, Friday's 0.19%, Sunday's 94 K. Friday's other two numbers differ on purpose: the questions ask for the error relative to the measured period, which gives 15.3% and 22.9°, where the prototype measured from the model's period (18.0% and 22.8°). The answers are the same (issue #1). Tuesday draws its million numbers with Python's `random` module rather than NumPy's, so its digits differ (relative differences 1.4 × 10⁻⁵ and 2.9 × 10⁻¹⁴ rather than 2.1 × 10⁻⁵ and 9.2 × 10⁻¹⁵); the answers are the same.

Puzzle versions go up only when a puzzle's content changes, and `test/fixtures/bank-v1.json` pins the first edition, so later additions can never change a published puzzle. Its Friday to Sunday launched the game (2026-12-04 to 06), and its Monday to Thursday open the first full week (2026-12-07 to 10). Corrections re-pin it, most recently the repeated words of issue #21. The first was for issue #1, when every Validation puzzle gained its table of measurements; launch-day puzzle #1 and the 15 Unlimited Validation questions are at version 2, and no other daily Validation puzzle had been published yet.

Unlimited has a level picker from Monday to the Sunday capstone, and Skills in Stats tracks each theme.

## Preview

In GitHub Desktop, choose **Repository > Show in Finder** and double-click `index.html`. Add `?date=2026-12-14` to the address for a Monday, `?date=2026-12-17` for a Thursday (order of accuracy), or `?date=2026-12-20` for a Sunday capstone.

## Publishing and FablesCore

As for ScaleFables: `.github/workflows/publish.yml` tests, builds `dist/` with only daily puzzles through today, and deploys to GitHub Pages every day and on every push to `main` (one-time setup: **Settings > Pages**, source **GitHub Actions**). The `fables-core` folder is FablesCore, kept current by the **Update FablesCore** workflow (one-time setup: **Settings > Actions > General**, allow Actions to create pull requests).

## Tests

`npm test` (Node 20 or later and Python 3): the committed bank is what the builder makes, and the build reruns every assert; the first edition is unchanged; a Friday-to-Sunday launch week and 13 weeks follow the ramp with a Sunday capstone each week, no gaps and no repeated object; at least 100 Unlimited questions from every theme; the clarity rules, and that they catch what they should; well-formed answers with no duplicate choices; powers of ten 1000× apart; every numeric explanation says it was computed; daily code is at most 8 lines and tables at most 4 columns; the seed week matches the prototype; and the published site holds only puzzles through today. `test/numerics.test.js` checks the arithmetic underneath: float32 rounding, the exact pendulum period, and textbook orders of accuracy.

## Icon

Two options, both in the family style:

- **A, in use (`icon.json`):** two interlocking check marks, one in amber.
- **B (`tools/icon-option-b/`):** a check mark in amber over a small graph line.

To switch to B, copy `tools/icon-option-b/icon.json` over `icon.json`, change `"out"` to `"icons"`, and run `npm run icon`.

## Phases

- **Phase 1 (this version):** the seven daily themes, 13 weeks of daily puzzles after launch week, and 105 Unlimited questions.
- **Phase 2:** evidence about practice, the research software science side ("Does this study actually show that code review reduces defects?"), each puzzle anchored to a real, citable study that Michael has read and approved; sustainability calls (fork or contribute upstream, dependency risk); uncertainty quantification basics; and reviewing AI-generated code for silent numerical errors.

## License

Code is under the [MIT License](LICENSE). Puzzles, documents and other content are under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); see [LICENSE-CONTENT](LICENSE-CONTENT). The footer of every page says which covers what: "© 2026 Michael A. Heroux. Code under MIT, content under CC BY 4.0."

## Image policy

No photos or likenesses of any real person, living or dead, appear in this repo or on anything built from it. All images are created together with Claude, so Michael A. Heroux owns them and they are licensed CC BY 4.0. The only exception is Michael himself: his standard professional portrait and an occasional informal photo. Any other exception needs Michael's explicit approval for that specific case. Future contributors, including AI coding sessions, must follow this policy.
