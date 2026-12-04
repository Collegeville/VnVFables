# Puzzle data

> **Spoiler notice:** the puzzles and their answers are open content, and you're welcome to browse them. Reading ahead will spoil your own fun, so play first: [play VnVFables](https://collegeville.github.io/VnVFables/).

This folder holds VnVFables puzzles and their answers.

- `bank-v1.json` pins the first edition of the bank: `test/bank.test.js` checks that every puzzle in it stays exactly as it was. A deliberate correction re-pins it and bumps that puzzle's `puzzleVersion`; adding weeks never may.
- `prototype-week1.json` is the handoff's prototype of week 1 (made by its `build_week1.py` with NumPy, SciPy and mpmath). `test/bank.test.js` checks that the ported week 1 gives the same answers, and the same numbers wherever the computation is the same.
