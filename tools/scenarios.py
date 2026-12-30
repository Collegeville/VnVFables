"""VnVFables: every puzzle object and its questions, with every answer and every number in an
explanation computed here (tools/numerics.py), never written by hand.

    python3 -I tools/scenarios.py < request.json > puzzles.json

A request names what to make: {"days": [{"theme": "vv", "seed": "...", "variant": 0}], "unlimited": [...]}.
Each theme draws an object from its seed and computes every claim, with asserts. A draw whose answer
is not clear (a computed value too close to the boundary between two choices) is dropped and drawn
again with the next seed: never fudged. Week 1 is the seed content of the handoff, ported from its
prototype builder with every assert kept (the `w1_` functions).

The clarity rules for choices:
  * Powers of ten are at least 1000× apart, and the computed value sits at least a factor of 10
    from any boundary between choices.
  * Percentages are 10× apart, and the computed value sits at least a factor of 2 from any boundary.
  * A threshold's choices are at least 2.5× apart, and the computed value is within 10% of its choice.
  * Observed orders of accuracy are kept only when every one is within 0.15 of a whole number.
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # run with python3 -I, which leaves this folder out
import numerics as N  # noqa: E402
from numerics import pow10, sci, pct  # noqa: E402


class Skip(Exception):
    """This draw has no clear answer; draw again."""


def need(ok, why):
    if not ok:
        raise Skip(why)


# ---------------------------------------------------------------- choices
def labels(xs):
    return [{'label': x} for x in xs]


def pair(answer, a='Verification', b='Validation'):
    return labels([a, b]), answer


def window(r, k, spacing, count, lo, hi):
    """`count` evenly spaced values that include k at a random place, kept inside [lo, hi]."""
    starts = [k - spacing * j for j in range(count) if lo <= k - spacing * j and k - spacing * j + spacing * (count - 1) <= hi]
    need(starts, 'no room for the choices')
    s = r.choice(starts)
    return [s + spacing * j for j in range(count)]


def pick_power(value, exponents):
    """The prototype's rule: the choice 10^e nearest to value (in log scale), with value at least a
    factor of 10 from any boundary between choices."""
    lv = math.log10(value)
    idx = min(range(len(exponents)), key=lambda i: abs(lv - exponents[i]))
    exps = sorted(exponents)
    bounds = [(exps[i] + exps[i + 1]) / 2 for i in range(len(exps) - 1)]
    assert all(abs(lv - b) >= 1.0 for b in bounds), f'{value:.3g} too close to a choice boundary'
    return idx


def power_choices(r, value, lo=-18, hi=1, count=4):
    """Powers of ten 1000× apart; the computed value must be at least a factor of 10 from a boundary."""
    lv = math.log10(value)
    k = round(lv)
    need(abs(lv - k) <= 0.5, f'{value:.3g} is too close to a boundary')
    exps = window(r, k, 3, count, lo, hi)
    assert pick_power(value, exps) == exps.index(k)
    return labels([pow10(e) for e in exps]), exps.index(k)


NICE = [1, 2, 5]


def pct_label(v):
    return f'{v:g}%'


def pct_choices(r, value):
    """Percentages 10× apart (each 1, 2 or 5 times a power of ten); the computed value is at least a
    factor of 2 from the boundary to the next choice."""
    best = min(((c, e) for c in NICE for e in range(-3, 4)), key=lambda ce: abs(math.log10(value / (ce[0] * 10 ** ce[1]))))
    c, e = best
    need(abs(math.log10(value / (c * 10 ** e))) <= 0.2, 'percentage too far from a choice')
    exps = window(r, e, 1, 4, -2, 3)
    vals = [round(c * 10.0 ** x, 6) for x in exps]
    return labels([pct_label(v) for v in vals]), exps.index(e)


def threshold_choices(r, value, fmt, lo=None, hi=None):
    """The computed threshold, shown rounded, among three others at least 2.5× away."""
    shown = float(fmt(value))
    need(abs(shown - value) <= 0.1 * value, 'rounding moves the threshold too far')
    others = [m for m in (0.2, 0.4, 2.5, 5) if (lo is None or value * m >= lo) and (hi is None or value * m <= hi)]
    need(len(others) >= 3, 'no room for the other choices')
    picked = sorted(r.sample(others, 3) + [1])
    vals = [float(fmt(value * m)) for m in picked]
    need(len(set(vals)) == 4, 'choices collide after rounding')
    return vals, picked.index(1)


def shuffle_with_answer(r, items, answer):
    order = list(range(len(items)))
    r.shuffle(order)
    return [items[i] for i in order], order.index(answer)


def g6(v):
    return f'{v:.6f}'.rstrip('0').rstrip('.') if abs(v) >= 1e-4 or v == 0 else sci(v, 3)


# ================================================================ Monday: verification or validation?
LEVEL = {'vv': 1, 'reproducibility': 2, 'tests': 3, 'order': 4, 'validation': 5, 'provenance': 6, 'capstone': 7}
LABEL = {'vv': 'Classify', 'reproducibility': 'Reproducibility', 'tests': 'Tests', 'order': 'Order', 'validation': 'Validation', 'provenance': 'Provenance', 'capstone': 'Capstone'}

DOMAINS = [
    dict(what='simulates heat flowing through a metal rod', conserved='heat energy',
         lab='thermocouple readings from a real rod heated in the lab', field='temperatures logged on a real rod during a factory test'),
    dict(what='models groundwater flowing through soil', conserved='mass of water',
         lab='water levels measured in a sand tank in the lab', field='water levels measured in real wells over a dry summer'),
    dict(what='predicts how a river floods its banks', conserved='volume of water',
         lab='depths measured in a scale model of the river channel', field='gauge readings from a real flood five years ago'),
    dict(what='tracks smoke spreading from a chimney', conserved='mass of pollutant',
         lab='concentrations measured in a wind tunnel', field='sensor readings downwind of a real chimney'),
    dict(what='computes how a loaded steel beam bends', conserved='energy (the beam is undamped)',
         lab='strain gauges on a real beam loaded in the lab', field='sensors on a real footbridge as people crossed it'),
    dict(what='models how a flu spreads through a town', conserved='number of people',
         lab='case counts from a controlled study in a boarding school', field='case counts from a real past outbreak'),
    dict(what='predicts how hot a battery pack gets while charging', conserved='energy',
         lab='temperatures measured on a real pack charging in the lab', field='temperatures logged in real cars on hot days'),
    dict(what='predicts the tides in a bay', conserved='volume of water',
         lab='levels measured in a wave tank model of the bay', field='a year of real tide-gauge records'),
    dict(what='computes a satellite’s orbit', conserved='energy (no drag is modeled)',
         lab='positions from radar tracking of a real satellite', field='GPS fixes reported by a real satellite'),
    dict(what='models blood flowing through an artery', conserved='volume of blood',
         lab='flow measured in a glass model of the artery', field='ultrasound measurements from volunteers in a clinical study'),
    dict(what='simulates the air behind a wind turbine', conserved='mass of air',
         lab='speeds measured behind a model turbine in a wind tunnel', field='lidar measurements behind a real turbine'),
    dict(what='models a glacier sliding downhill', conserved='mass of ice',
         lab='flow measured in a laboratory ice block', field='GPS stakes on a real glacier over ten years'),
]

VERIF = [
    ('They ran the code on a problem with a known exact answer and compared.',
     'Comparing to a known exact solution checks that the code solves its equations correctly. That is verification.'),
    ('They halved the grid spacing and checked that the error shrank as fast as the method promises.',
     'A convergence study checks the code against the mathematics of its own method, with no measurements involved. That is verification.'),
    ('They chose a smooth made-up solution, worked out the source term that produces it, and checked that the code returns it.',
     'This is a manufactured solution: an exact answer to the code’s own equations, so matching it checks the code, not the physics. That is verification.'),
    ('They checked that the total {conserved}, which the equations conserve, stays constant to roundoff.',
     'Conservation is a property of the equations themselves, so this checks that the code solves them correctly. That is verification.'),
    ('They compared with a second code, written independently, that solves the same equations.',
     'Two codes solving the same equations should agree whatever the real world does: this checks the solving, not the model. That is verification.'),
    ('They halved the time step and checked that the answer changed by less than their error tolerance.',
     'Refining the step checks how accurately the equations are solved, with no measurements involved. That is verification.'),
]
VALID = [
    ('They compared the simulation with {lab}.',
     'Comparing to measurements of the real world checks whether the equations describe it. That is validation.'),
    ('They compared predictions with {field}.',
     'Comparing to observations of the real system checks whether the model is the right one. That is validation.'),
    ('They checked whether the predictions fall inside the error bars of {lab}.',
     'Measurements, with their uncertainty, are the test of whether the model describes reality. That is validation.'),
    ('They asked another group for {field}, data the team had never seen, and compared.',
     'Comparing to data from the real system, held back from the team, is a blind test of the model. That is validation.'),
]
BUG_OR_MODEL = [
    ('The code disagrees with the exact solution of its own equations.', 0,
     'A correct code must reproduce the exact solution of its own equations, so the problem is in the code.'),
    ('A convergence study shows the error shrinking at first order, where the method promises second order.', 0,
     'The rate the error shrinks at is set by the mathematics, not the physics, so a wrong rate points to the code.'),
    ('The code matches the exact solution of its equations to many digits, but misses {lab} by 15%.', 1,
     'The equations are solved right, so the gap is between the equations and reality: a limit of the model.'),
    ('Refining the grid no longer changes the answer, yet it still misses {field} by far more than their error bars.', 1,
     'A converged answer that disagrees with reality means the equations themselves leave something out: a limit of the model.'),
]


def fill(text, d):
    return text.format(**d)


def classify_part(check, d, verif):
    text, why = check
    c, a = pair(0 if verif else 1)
    return {'label': 'Classify', 'kind': 'pair', 'prompt': f'{fill(text, d)} Verification or validation?', 'choices': c, 'answer': a,
            'explanation': why, 'lead': 'Here is one check they ran.'}


def bug_part(item, d):
    text, ans, why = item
    c, a = pair(ans, 'A bug in the code', 'A limit of the model')
    return {'label': 'Classify', 'kind': 'pair', 'prompt': f'{fill(text, d)} A bug in the code, or a limit of the model?', 'choices': c, 'answer': a,
            'explanation': why, 'lead': 'Here is something they found.'}


def vv(r, variant):
    d = r.choice(DOMAINS)
    kind = variant % 3
    # The title says which part holds what (VnVFables issue #4); each part's 'lead' replaces that
    # sentence when the part is shown alone in Unlimited.
    title = f'A team has a code that {d["what"]}.'
    if kind == 0:  # three checks, with both kinds present
        n_verif = r.choice([1, 2])
        checks = [(c, True) for c in r.sample(VERIF, n_verif)] + [(c, False) for c in r.sample(VALID, 3 - n_verif)]
        r.shuffle(checks)
        parts = [classify_part(c, d, v) for c, v in checks]
        parts_note = 'They ran three checks, and each part of today\'s puzzle (a, b and c) describes one.'
    elif kind == 1:  # two checks and one discrepancy
        checks = [(r.choice(VERIF), True), (r.choice(VALID), False)]
        r.shuffle(checks)
        parts = [classify_part(c, d, v) for c, v in checks] + [bug_part(r.choice(BUG_OR_MODEL), d)]
        parts_note = 'Parts a and b each describe a check they ran, and part c something they found.'
    else:  # pick the odd one out, then two discrepancies
        want_valid = r.random() < 0.5
        odd = r.choice(VALID if want_valid else VERIF)
        rest = r.sample(VERIF if want_valid else VALID, 3)
        opts, ans = shuffle_with_answer(r, [odd] + rest, 0)
        word = 'validation' if want_valid else 'verification'
        parts = [{'label': 'Classify', 'kind': 'pick', 'prompt': f'Which one of these checks is {word}?',
                  'choices': labels([fill(t, d).removeprefix('They ').rstrip('.').capitalize() for t, _ in opts]), 'answer': ans,
                  'explanation': fill(odd[1], d).replace('That is', 'That one is') + f' The other three are {"verification" if want_valid else "validation"}.', 'lead': 'Here are four checks they ran.'}]
        parts_note = 'Part a lists four checks they ran, and parts b and c each describe something they found.'
        b1, b2 = r.sample([x for x in BUG_OR_MODEL if x[1] == 0], 1) + r.sample([x for x in BUG_OR_MODEL if x[1] == 1], 1)
        two = [b1, b2]
        r.shuffle(two)
        parts += [bug_part(x, d) for x in two]
    return {'concept': 'vv', 'context': {'kind': 'scenario', 'title': title}, 'partsNote': parts_note, 'parts': parts,
            'moral': r.choice([
                'Verification asks: did we solve the equations right? Validation asks: did we solve the right equations?',
                'Checking the code against mathematics is verification; checking the model against reality is validation.',
                'A code can be right and the model wrong, or the other way round: check both.',
            ])}


def w1_monday(r, variant):
    return {
        'concept': 'vv',
        'context': {'kind': 'scenario', 'title': 'A team has a code that simulates heat flowing through a metal rod.'},
        'partsNote': 'They ran three checks, and each part of today\'s puzzle (a, b and c) describes one.',
        'parts': [
            {'label': 'Classify', 'kind': 'pair', 'prompt': 'They ran the code on a problem with a known exact answer and compared. Verification or validation?',
             'choices': labels(['Verification', 'Validation']), 'answer': 0,
             'explanation': 'Comparing to a known exact solution checks that the code solves its equations correctly. That is verification.'},
            {'label': 'Classify', 'kind': 'pair', 'prompt': 'They heated a real rod in the lab and compared thermocouple readings to the simulation. Verification or validation?',
             'choices': labels(['Verification', 'Validation']), 'answer': 1,
             'explanation': 'Comparing to measurements of the real world checks whether the equations describe the rod. That is validation.'},
            {'label': 'Classify', 'kind': 'pair', 'prompt': 'They halved the grid spacing and checked that the error shrank as the method promises. Verification or validation?',
             'choices': labels(['Verification', 'Validation']), 'answer': 0,
             'explanation': 'A convergence study checks the code against the mathematics of its own method, with no lab data involved. That is verification.'},
        ],
        'moral': 'Verification asks: did we solve the equations right? Validation asks: did we solve the right equations?',
    }


# ================================================================ Tuesday: reproducibility
def sum_facts(n, threads, seed):
    rng = random.Random(seed)
    x64 = [rng.random() for _ in range(n)]
    res = {}
    for fmt in ('float32', 'float64'):
        x = [N.f32(v) for v in x64] if fmt == 'float32' else x64
        exact = math.fsum(x)  # the exact sum of the stored values, correctly rounded
        serial = N.running_sum(x, fmt)
        threaded = N.threaded_sum(x, threads, fmt)
        res[fmt] = dict(serial=serial, threaded=threaded, diff=abs(serial - threaded) / abs(serial),
                        err_serial=abs(serial - exact) / exact, err_threaded=abs(threaded - exact) / exact)
    return res


def w1_tuesday(r, variant):
    res = sum_facts(1_000_000, 4, 2026)
    r32, r64 = res['float32'], res['float64']
    assert r32['serial'] != r32['threaded']
    exps32 = [-2, -5, -8, -11]
    exps64 = [-8, -11, -14, -17]
    a_idx = pick_power(r32['diff'], exps32)
    b_idx = pick_power(r64['diff'], exps64)
    assert r32['err_threaded'] < r32['err_serial']  # the threaded run is the more accurate one
    return {
        'concept': 'reproducibility',
        'context': {'kind': 'code',
                    'title': 'One million random numbers between 0 and 1 (seed 2026) are added up twice: once by a single thread, left to right, '
                             'and once by 4 threads that each total a quarter, then combine their four totals. No line of code changed between the runs.',
                    'lines': ['serial   = sum(x)                      # one running total',
                              'threaded = sum(sum(q) for q in quarters(x))  # 4 running totals']},
        'parts': [
            {'label': 'Reproducibility', 'kind': 'pick', 'format': 'float32',
             'prompt': 'In float32, about how big is the relative difference between the two answers?',
             'choices': labels([pow10(e) for e in exps32]), 'answer': a_idx,
             'explanation': f'Computed: serial {r32["serial"]:.2f}, threaded {r32["threaded"]:.2f}, relative difference {sci(r32["diff"])}. '
                            'Floating-point addition is not associative, so a different order gives a different rounding.'},
            {'label': 'Reproducibility', 'kind': 'pick', 'format': 'float64', 'solo': False,
             'prompt': 'Same data, same two orders, in float64. About how big is the relative difference now?',
             'choices': labels([pow10(e) for e in exps64]), 'answer': b_idx,
             'explanation': f'Computed: relative difference {sci(r64["diff"])}. Float64 shrinks the gap a lot, but the runs still disagree in the last digits.'},
            {'label': 'Reproducibility', 'kind': 'pick', 'format': 'float32',
             'prompt': 'In float32, which run is closer to the exact sum?',
             'choices': labels(['The serial run', 'The 4-thread run', 'They are equally close']), 'answer': 1,
             'explanation': f'Computed relative errors: serial {sci(r32["err_serial"])}, threaded {sci(r32["err_threaded"])}. '
                            'Four shorter running totals each lose less, so the run that “changed” is actually the better one.'},
        ],
        'moral': 'Two runs that disagree are not proof of a bug, and the old answer is not automatically the right one.',
    }


def repro_sum(r, variant):
    n = r.choice([100_000, 200_000, 500_000])
    threads = r.choice([2, 8, 16])
    seed = r.randint(1, 9999)
    res = sum_facts(n, threads, seed)
    r32, r64 = res['float32'], res['float64']
    need(r32['serial'] != r32['threaded'] and r64['serial'] != r64['threaded'], 'the runs agree')
    ca, aa = power_choices(r, r32['diff'], lo=-14, hi=-1)
    cb, ab = power_choices(r, r64['diff'], lo=-20, hi=-5)
    better = 'threaded' if r32['err_threaded'] < r32['err_serial'] else 'serial'
    ratio = max(r32['err_threaded'], r32['err_serial']) / min(r32['err_threaded'], r32['err_serial'])
    need(ratio >= 3, 'neither run is clearly closer')
    words = f'{n:,}'
    return {
        'concept': 'reproducibility',
        'context': {'kind': 'code',
                    'title': f'{words} random numbers between 0 and 1 (seed {seed}) are added up twice: once by a single thread, left to right, '
                             f'and once by {threads} threads that each total an equal share, then combine their {threads} totals in order. '
                             'No line of code changed between the runs.',
                    'lines': ['serial   = sum(x)                              # one running total',
                              f'threaded = sum(sum(s) for s in shares(x, {threads}))   # {threads} running totals']},
        'parts': [
            {'label': 'Reproducibility', 'kind': 'pick', 'format': 'float32',
             'prompt': 'In float32, about how big is the relative difference between the two answers?', 'choices': ca, 'answer': aa,
             'explanation': f'Computed: serial {r32["serial"]:.2f}, threaded {r32["threaded"]:.2f}, relative difference {sci(r32["diff"])}. '
                            'Floating-point addition is not associative: a different order rounds differently.'},
            {'label': 'Reproducibility', 'kind': 'pick', 'format': 'float64',
             'prompt': 'In float64, about how big is the relative difference between the two answers?', 'choices': cb, 'answer': ab,
             'explanation': f'Computed: relative difference {sci(r64["diff"])}. Float64 shrinks the gap, but the runs still disagree in the last digits.'},
            {'label': 'Reproducibility', 'kind': 'pick', 'format': 'float32',
             'prompt': 'In float32, which run is closer to the exact sum of the stored numbers?',
             'choices': labels(['The serial run', f'The {threads}-thread run', 'They are equally close']), 'answer': 1 if better == 'threaded' else 0,
             'explanation': f'Computed relative errors: serial {sci(r32["err_serial"])}, threaded {sci(r32["err_threaded"])}. '
                            + ('Shorter running totals each lose less, so the run that changed is the better one.' if better == 'threaded'
                               else 'Here the single running total happened to land closer.')},
        ],
        'moral': r.choice(['Two runs that disagree are not proof of a bug, and the old answer is not automatically the right one.',
                           'Change the order of a floating-point sum and you change its last digits.']),
    }


def mc_pi(n, seed):
    rng = random.Random(seed)
    inside = 0
    for _ in range(n):
        x, y = rng.random(), rng.random()
        if x * x + y * y <= 1.0:
            inside += 1
    return 4.0 * inside / n


def repro_seed(r, variant):
    n = r.choice([10_000, 20_000, 50_000, 100_000])
    s1, s2 = r.sample(range(1000, 99999), 2)
    e1, e2 = mc_pi(n, s1), mc_pi(n, s2)
    diff = abs(e1 - e2)
    need(diff > 0, 'the runs agree')
    c, a = power_choices(r, diff, lo=-11, hi=1, count=3)
    sd = 4 * math.sqrt(math.pi / 4 * (1 - math.pi / 4) / n)  # one estimate's standard deviation
    assert diff < 3 * math.sqrt(2) * sd, 'the gap must be ordinary chance'
    # Which change makes reruns identical? Run each change twice, with two clock seeds, and compare.
    same_seed = mc_pi(n, 7) == mc_pi(n, 7)
    more = mc_pi(10 * n, s1) == mc_pi(10 * n, s2)
    assert same_seed and not more
    opts = ['Fix the seed, and record it', 'Use 10 times more samples', 'Switch to float64', 'Run on a faster machine']
    ch, ans = shuffle_with_answer(r, opts, 0)
    return {
        'concept': 'reproducibility',
        'context': {'kind': 'code',
                    'title': f'A script estimates π by throwing {n:,} random points at a square and counting how many land inside a quarter circle. '
                             'It never sets a seed, so each run draws a new one from the clock. Two runs, same code, same machine, in float64: '
                             f'the first prints {e1:.5f}, the second {e2:.5f}.',
                    'lines': ['pts = [(random(), random()) for _ in range(n)]', 'inside = sum(x*x + y*y <= 1 for x, y in pts)', 'print(4 * inside / n)']},
        'parts': [
            {'label': 'Reproducibility', 'kind': 'pick', 'format': 'float64',
             'prompt': 'About how big is the absolute difference between the two estimates?', 'choices': c, 'answer': a,
             'explanation': f'Computed: |{e1:.5f} − {e2:.5f}| = {sci(diff)}.'},
            {'label': 'Reproducibility', 'kind': 'pick',
             'prompt': 'Is the difference a sign of a bug?',
             'choices': labels(['No: it is the ordinary scatter of random sampling', 'Yes: π is a fixed number', 'Yes: the arithmetic is unstable']), 'answer': 0,
             'explanation': f'Computed: one estimate with {n:,} points scatters by about {sci(sd)} (one standard deviation), so a gap of {sci(diff)} is ordinary chance.'},
            {'label': 'Reproducibility', 'kind': 'pick',
             'prompt': 'Which one change makes two runs print exactly the same number?', 'choices': labels(ch), 'answer': ans,
             'explanation': f'Computed: two runs with the same fixed seed print the same digits. With {10 * n:,} points and clock seeds, two runs printed '
                            f'{mc_pi(10 * n, s1):.5f} and {mc_pi(10 * n, s2):.5f}: closer, but still different.'},
        ],
        'moral': 'An unrecorded seed makes a result impossible to repeat exactly.',
    }


ROOT_FUNCS = [
    ('x³ − 2x − 5', lambda x: x ** 3 - 2 * x - 5, 2.0, 3.0),
    ('cos x − x', lambda x: math.cos(x) - x, 0.0, 1.0),
    ('e⁻ˣ − x', lambda x: math.exp(-x) - x, 0.0, 1.0),
    ('x² − 2', lambda x: x * x - 2, 1.0, 2.0),
    ('ln x + x − 2', lambda x: math.log(x) + x - 2, 1.0, 2.0),
]


def repro_pin(r, variant):
    name, f, lo, hi = r.choice(ROOT_FUNCS)
    old_e, new_e = r.choice([(-12, -6), (-12, -5), (-10, -4), (-14, -7)])
    old = N.bisect_root(f, lo, hi, 10.0 ** old_e)
    new = N.bisect_root(f, lo, hi, 10.0 ** new_e)
    true = N.bisect_root(f, lo, hi, 0.0)  # to adjacent floats: the true root in float64
    diff = abs(old - new) / abs(old)
    need(diff > 0, 'the versions agree')
    c, a = power_choices(r, diff, lo=-16, hi=-1)
    assert abs(old - true) <= 10.0 ** old_e and abs(new - true) <= 10.0 ** new_e, 'each answer is within its own tolerance'
    opts = ['Pin rootkit’s version in the lockfile', 'Switch to float32', 'Set a random seed', 'Run on one thread']
    ch, ans = shuffle_with_answer(r, opts, 0)
    v_old, v_new = r.choice([('1.4.2', '2.0.0'), ('0.9.1', '1.0.0'), ('3.2.0', '4.0.1')])
    return {
        'concept': 'reproducibility',
        'context': {'kind': 'code',
                    'title': f'An analysis finds the root of f(x) = {name} on [{lo:g}, {hi:g}] with rootkit, a small (invented) bisection library. '
                             f'The lockfile does not pin rootkit. Version {v_old} stopped when the bracket was narrower than {pow10(old_e)}; '
                             f'a fresh install pulled version {v_new}, which changed that default to {pow10(new_e)}. The analysis code did not change.',
                    'lines': ['from rootkit import find_root', f'x = find_root(f, {lo:g}, {hi:g})   # tolerance: the library default']},
        'parts': [
            {'label': 'Reproducibility', 'kind': 'pick', 'format': 'float64',
             'prompt': f'In float64, about how big is the relative difference between the roots from versions {v_old} and {v_new}?', 'choices': c, 'answer': a,
             'explanation': f'Computed: {v_old} gives {old:.15f}, {v_new} gives {new:.15f}; relative difference {sci(diff)}.'},
            {'label': 'Reproducibility', 'kind': 'pick',
             'prompt': f'Is version {v_new}’s answer wrong?',
             'choices': labels([f'No: each answer is within its own tolerance of the true root', f'Yes: version {v_new} has a bug', f'Yes: version {v_old} was wrong all along']), 'answer': 0,
             'explanation': f'Computed: the true root is {true:.15f}; {v_old} is off by {sci(abs(old - true))} and {v_new} by {sci(abs(new - true))}, each inside its tolerance. '
                            'Both are right for what they were asked; they were asked different things.'},
            {'label': 'Reproducibility', 'kind': 'pick',
             'prompt': 'Which one change would have kept a rerun identical to the original?', 'choices': labels(ch), 'answer': ans,
             'explanation': f'Computed: with {v_old} pinned, a rerun gives {old:.15f} again, digit for digit. The library changed, not the code.'},
        ],
        'moral': 'An unpinned dependency can change your answer without changing your code.',
    }


def fma64(a, b, c):
    """a*b + c with one rounding, as a fused multiply-add does (exact rational arithmetic)."""
    from fractions import Fraction as Fr
    return float(Fr(a) * Fr(b) + Fr(c))


def repro_fma(r, variant):
    from fractions import Fraction as Fr
    cval = round(r.uniform(1.5, 9.5), 3)
    rel = 10.0 ** -r.choice([6, 7, 8])
    b = 2 * math.sqrt(cval) * (1 + rel * r.uniform(0.3, 0.9))
    plain = b * b - 4.0 * cval  # two roundings: b*b, then the subtraction
    fused = fma64(b, b, -4.0 * cval)  # one rounding
    exact = float(Fr(b) * Fr(b) - 4 * Fr(cval))
    need(plain != fused and exact != 0, 'the builds agree')
    diff = abs(plain - fused) / abs(exact)
    c, a = power_choices(r, diff, lo=-16, hi=0)
    e_plain, e_fused = abs(plain - exact) / abs(exact), abs(fused - exact) / abs(exact)
    need(e_plain > 3 * max(e_fused, 1e-300), 'the fused build is not clearly closer')
    return {
        'concept': 'reproducibility',
        'context': {'kind': 'code',
                    'title': f'A code computes the discriminant b² − 4ac of a quadratic with a = 1, c = {cval:g} and b = {b!r}, in float64. '
                             'The same source is compiled twice: once plainly, and once with a flag that lets the compiler fuse b*b − 4*a*c into one '
                             'fused multiply-add (FMA), which rounds once instead of twice.',
                    'lines': ['disc = b*b - 4*a*c']},
        'parts': [
            {'label': 'Reproducibility', 'kind': 'pick', 'format': 'float64',
             'prompt': 'About how big is the difference between the two builds’ answers, relative to the exact discriminant?', 'choices': c, 'answer': a,
             'explanation': f'Computed: plain {sci(plain, 12)}, fused {sci(fused, 12)}, exact {sci(exact, 12)}; relative difference {sci(diff)}. '
                            'b² and 4ac nearly cancel, so one extra rounding of b² shows up hugely in what is left.'},
            {'label': 'Reproducibility', 'kind': 'pick', 'format': 'float64',
             'prompt': 'Which build is closer to the exact discriminant?',
             'choices': labels(['The plain build', 'The FMA build', 'They are equally close']), 'answer': 1,
             'explanation': f'Computed relative errors: plain {sci(e_plain)}, fused {sci(e_fused)}. The fused build skips the rounding of b*b.'},
            {'label': 'Reproducibility', 'kind': 'pick',
             'prompt': 'Is either build broken?',
             'choices': labels(['No: both follow the rules, and the formula amplifies one rounding', 'Yes: the plain build', 'Yes: the FMA build']), 'answer': 0,
             'explanation': f'Computed: each build’s answer is what IEEE arithmetic gives for its own sequence of roundings; the subtraction of nearly equal numbers '
                            f'turns a rounding of about {pow10(-16)} into a relative error of {sci(e_plain)}.'},
        ],
        'moral': 'Compiler flags are part of the computation: record them with the result.',
    }


def reproducibility(r, variant):
    return [repro_sum, repro_seed, repro_pin, repro_fma][variant % 4](r, variant)


# ================================================================ Wednesday: which test catches it?
# The code shown is the code run: each function's source is executed as written, with a small
# stand-in for the few NumPy calls the trapezoid uses, and every test is run against it.
class Vec(list):
    def _op(self, o, fn):
        return Vec(fn(a, b) for a, b in zip(self, o)) if isinstance(o, list) else Vec(fn(a, o) for a in self)

    def __add__(self, o): return self._op(o, lambda a, b: a + b)
    def __radd__(self, o): return self._op(o, lambda a, b: b + a)
    def __sub__(self, o): return self._op(o, lambda a, b: a - b)
    def __mul__(self, o): return self._op(o, lambda a, b: a * b)
    def __rmul__(self, o): return self._op(o, lambda a, b: b * a)

    def sum(self):
        return sum(self, 0.0)


class NP:
    pi = math.pi

    @staticmethod
    def linspace(a, b, n):
        step = (b - a) / (n - 1)
        xs = Vec(a + i * step for i in range(n))
        xs[-1] = b
        return xs

    @staticmethod
    def ones_like(x):
        return Vec([1.0] * len(x))

    @staticmethod
    def sin(x):
        return Vec(math.sin(v) for v in x) if isinstance(x, list) else math.sin(x)

    @staticmethod
    def isfinite(x):
        return math.isfinite(x)


def T(text, short, call, expect=None, tol=None, check='close'):
    return dict(text=text, short=short, call=call, expect=expect, tol=tol, check=check)


def tol_text(e):
    return pow10(e)


FUNCS = {
    'trapezoid': dict(
        intro='An AI assistant wrote trapezoid(f, a, b, n), which should integrate f from a to b with the trapezoid rule, using n equally spaced points (the first at a, the last at b). It has one bug. Four tests were written for it.',
        code=['def trapezoid(f, a, b, n):', '    x = np.linspace(a, b, n)', '    h = (b - a) / n', '    y = f(x)', '    return h * (y.sum() - 0.5 * (y[0] + y[-1]))'],
        bug=2, fix='    h = (b - a) / (n - 1)', why='n points make n − 1 intervals, so h should be (b − a) / (n − 1).',
        pool=lambda r: [
            T('Integrate f(x) = 0 on [0, 1] with n = {n}; expect 0 within ' + tol_text(-6), 'f = 0', 'trapezoid(lambda x: 0 * x, 0, 1, {n})', 0.0, 1e-6),
            T('Integrate f(x) = x on [0, 1] with n = {n}; expect 0.5 within ' + tol_text(-6), 'f = x', 'trapezoid(lambda x: x, 0, 1, {n})', 0.5, 1e-6),
            T('Check the result is a finite number for f(x) = sin(x) on [0, π]', 'finite result', 'trapezoid(np.sin, 0, np.pi, 101)', check='finite'),
            T('Integrate f(x) = 1 on [0, 1] with n = 1001; expect 1 within ' + tol_text(-2), 'f = 1, loose tolerance', 'trapezoid(np.ones_like, 0, 1, 1001)', 1.0, 1e-2),
            T('Integrate f(x) = sin(x) on [−π, π] with n = {n}; expect 0 within ' + tol_text(-9), 'f = sin x, symmetric', 'trapezoid(np.sin, -np.pi, np.pi, {n})', 0.0, 1e-9),
            T('Integrate f(x) = 1 on [0, 2] with n = 3; expect 2 within ' + tol_text(-6), 'f = 1, n = 3', 'trapezoid(np.ones_like, 0, 2, 3)', 2.0, 1e-6),
            T('Integrate f(x) = x on [0, 1] with n = 2001; expect 0.5 within ' + tol_text(-2), 'f = x, loose tolerance', 'trapezoid(lambda x: x, 0, 1, 2001)', 0.5, 1e-2),
        ]),
    'midpoint': dict(
        intro='An AI assistant wrote midpoint(f, a, b, n), which should integrate f from a to b with the midpoint rule, using n panels of equal width. It has one bug. Four tests were written for it.',
        code=['def midpoint(f, a, b, n):', '    h = (b - a) / n', '    total = 0.0', '    for i in range(n):', '        total += f(a + i * h)', '    return h * total'],
        bug=4, fix='        total += f(a + (i + 0.5) * h)', why='The midpoint rule samples the middle of each panel, a + (i + 0.5)h; this samples the left end.',
        pool=lambda r: [
            T('Integrate f(x) = 1 on [0, 1] with n = 10; expect 1 within ' + tol_text(-9), 'f = 1', 'midpoint(lambda x: 1.0, 0, 1, 10)', 1.0, 1e-9),
            T('Integrate f(x) = x on [0, 1] with n = {n}; expect 0.5 within ' + tol_text(-6), 'f = x', 'midpoint(lambda x: x, 0, 1, {n})', 0.5, 1e-6),
            T('Integrate f(x) = cos(x) on [0, 2π] with n = 8; expect 0 within ' + tol_text(-9), 'f = cos x, one full period', 'midpoint(math.cos, 0, 2 * math.pi, 8)', 0.0, 1e-9),
            T('Integrate f(x) = x² on [0, 1] with n = 1000; expect 1/3 within ' + tol_text(-2), 'f = x², loose tolerance', 'midpoint(lambda x: x * x, 0, 1, 1000)', 1 / 3, 1e-2),
            T('Check the result is a finite number for f(x) = eˣ on [0, 1]', 'finite result', 'midpoint(math.exp, 0, 1, 50)', check='finite'),
            T('Integrate f(x) = x on [−1, 1] with n = 20; expect 0 within ' + tol_text(-6), 'f = x, symmetric', 'midpoint(lambda x: x, -1, 1, 20)', 0.0, 1e-6),
            T('Integrate f(x) = 0 on [0, 5] with n = 10; expect 0 within ' + tol_text(-12), 'f = 0', 'midpoint(lambda x: 0.0, 0, 5, 10)', 0.0, 1e-12),
        ]),
    'variance': dict(
        intro='An AI assistant wrote sample_variance(xs), which should return the sample variance of the numbers in the list xs (the docstring says: divide by n − 1). It has one bug. Four tests were written for it.',
        code=['def sample_variance(xs):', '    n = len(xs)', '    mean = sum(xs) / n', '    ss = 0.0', '    for x in xs:', '        ss += (x - mean) ** 2', '    return ss / n'],
        bug=6, fix='    return ss / (n - 1)', why='The sample variance divides by n − 1, not n.',
        pool=lambda r: [
            T('[5, 5, 5]: expect 0 within ' + tol_text(-12), 'constant data', 'sample_variance([5, 5, 5])', 0.0, 1e-12),
            T('[2, 4]: expect 2 within ' + tol_text(-9), '[2, 4]', 'sample_variance([2, 4])', 2.0, 1e-9),
            T('[1, 2, 3, 4]: expect 5/3 within ' + tol_text(-6), '[1, 2, 3, 4]', 'sample_variance([1, 2, 3, 4])', 5 / 3, 1e-6),
            T('Check the result is not negative for [3, −1, 4, 1, 5]', 'not negative', 'sample_variance([3, -1, 4, 1, 5])', check='nonneg'),
            T('{m:,} random numbers in [0, 1): expect 1/12 within ' + tol_text(-2), 'many random numbers, loose tolerance', 'sample_variance(rand({m}))', 1 / 12, 1e-2),
            T('[0, 0, 0, 0, 0, 0]: expect 0 within ' + tol_text(-12), 'all zeros', 'sample_variance([0, 0, 0, 0, 0, 0])', 0.0, 1e-12),
            T('[10, 20]: expect 50 within ' + tol_text(-9), '[10, 20]', 'sample_variance([10, 20])', 50.0, 1e-9),
            T('[7, 7]: expect 0 within ' + tol_text(-12), '[7, 7]', 'sample_variance([7, 7])', 0.0, 1e-12),
        ]),
    'derivative': dict(
        intro='An AI assistant wrote derivative(f, x, h=1e-5), which should estimate f′(x) by a central difference, from the values of f at x − h and x + h. It has one bug. Four tests were written for it.',
        code=['def derivative(f, x, h=1e-5):', '    ahead = f(x + h)', '    behind = f(x - h)', '    return (ahead - behind) / h'],
        bug=3, fix='    return (ahead - behind) / (2 * h)', why='The two points are 2h apart, so the difference must be divided by 2h.',
        pool=lambda r: [
            T('f(x) = 7 at x = 1: expect 0 within ' + tol_text(-9), 'f = 7', 'derivative(lambda x: 7.0, 1.0)', 0.0, 1e-9),
            T('f(x) = x² at x = 0: expect 0 within ' + tol_text(-9), 'f = x² at 0', 'derivative(lambda x: x * x, 0.0)', 0.0, 1e-9),
            T('f(x) = sin(x) at x = 0: expect 1 within ' + tol_text(-6), 'f = sin x at 0', 'derivative(math.sin, 0.0)', 1.0, 1e-6),
            T('f(x) = x at x = 3: expect 1 within ' + tol_text(-6), 'f = x at 3', 'derivative(lambda x: x, 3.0)', 1.0, 1e-6),
            T('Check the result is a finite number for f(x) = eˣ at x = 1', 'finite result', 'derivative(math.exp, 1.0)', check='finite'),
            T('f(x) = cos(x) at x = 0: expect 0 within ' + tol_text(-6), 'f = cos x at 0', 'derivative(math.cos, 0.0)', 0.0, 1e-6),
            T('f(x) = x³ at x = 0: expect 0 within ' + tol_text(-6), 'f = x³ at 0', 'derivative(lambda x: x ** 3, 0.0)', 0.0, 1e-6),
        ]),
    'euler': dict(
        intro='An AI assistant wrote euler(f, t0, y0, h, steps), a forward Euler solver for y′ = f(t, y): starting from y = y0 at time t0, it should take a number of steps (the argument steps), each of size h, and return the final y. It has one bug. Four tests were written for it.',
        code=['def euler(f, t0, y0, h, steps):', '    t, y = t0, y0', '    for k in range(steps):', '        y = y + h * f(t, y)', '        t = t0 + h', '    return y'],
        bug=4, fix='        t = t + h', why='Time must advance every step; this sets t to t0 + h every time, so t is stuck after the first step.',
        pool=lambda r: [
            T('y′ = 0, y(0) = 3, 100 steps of 0.01: expect 3 within ' + tol_text(-12), 'y′ = 0', 'euler(lambda t, y: 0.0, 0.0, 3.0, 0.01, 100)', 3.0, 1e-12),
            T('y′ = −y, y(0) = 1, 1000 steps of 0.001: expect e⁻¹ within ' + tol_text(-3), 'y′ = −y', 'euler(lambda t, y: -y, 0.0, 1.0, 0.001, 1000)', math.exp(-1), 1e-3),
            T('y′ = 1, y(0) = 0, 100 steps of 0.01: expect 1 within ' + tol_text(-9), 'y′ = 1', 'euler(lambda t, y: 1.0, 0.0, 0.0, 0.01, 100)', 1.0, 1e-9),
            T('y′ = t, y(0) = 0, 100 steps of 0.01: expect 0.5 within ' + tol_text(-2), 'y′ = t', 'euler(lambda t, y: t, 0.0, 0.0, 0.01, 100)', 0.5, 1e-2),
            T('y′ = cos(t), y(0) = 0, 1000 steps of 0.001: expect sin(1) within ' + tol_text(-2), 'y′ = cos t', 'euler(lambda t, y: math.cos(t), 0.0, 0.0, 0.001, 1000)', math.sin(1), 1e-2),
            T('y′ = t, y(0) = 0, one step of 0.1: expect 0 within ' + tol_text(-12), 'y′ = t, one step', 'euler(lambda t, y: t, 0.0, 0.0, 0.1, 1)', 0.0, 1e-12),
            T('y′ = 2y, y(0) = 1, 1000 steps of 0.001: expect e² within ' + tol_text(-1), 'y′ = 2y', 'euler(lambda t, y: 2 * y, 0.0, 1.0, 0.001, 1000)', math.exp(2), 1e-1),
        ]),
    'norm': dict(
        intro='An AI assistant wrote norm2(v), which should return the length (the 2-norm) of the vector v, given as a list of numbers. It has one bug. Four tests were written for it.',
        code=['def norm2(v):', '    total = 0.0', '    for x in v:', '        total += x', '    return math.sqrt(total)'],
        bug=3, fix='        total += x * x', why='The 2-norm adds up squares: total += x * x.',
        pool=lambda r: [
            T('[1, 0, 0]: expect 1 within ' + tol_text(-12), '[1, 0, 0]', 'norm2([1.0, 0.0, 0.0])', 1.0, 1e-12),
            T('[0, 0, 0]: expect 0 within ' + tol_text(-12), '[0, 0, 0]', 'norm2([0.0, 0.0, 0.0])', 0.0, 1e-12),
            T('[1, 1]: expect √2 within ' + tol_text(-12), '[1, 1]', 'norm2([1.0, 1.0])', math.sqrt(2), 1e-12),
            T('[3, 4]: expect 5 within ' + tol_text(-12), '[3, 4]', 'norm2([3.0, 4.0])', 5.0, 1e-12),
            T('[2, 2]: expect √8 within ' + tol_text(-12), '[2, 2]', 'norm2([2.0, 2.0])', math.sqrt(8), 1e-12),
            T('Check the result is not negative for [0.5, 0.25]', 'not negative', 'norm2([0.5, 0.25])', check='nonneg'),
            T('[−3, −4]: expect 5 within ' + tol_text(-12), '[−3, −4]', 'norm2([-3.0, -4.0])', 5.0, 1e-12),
            T('[0, 1, 0, 0]: expect 1 within ' + tol_text(-12), '[0, 1, 0, 0]', 'norm2([0.0, 1.0, 0.0, 0.0])', 1.0, 1e-12),
        ]),
    'interp': dict(
        intro='An AI assistant wrote interp(xs, ys, x), which should interpolate linearly in the table of points (xs[i], ys[i]), with xs ascending, and return the value at x. It has one bug. Four tests were written for it.',
        code=['def interp(xs, ys, x):', '    for i in range(len(xs) - 1):', '        if xs[i] <= x <= xs[i + 1]:', '            t = (x - xs[i]) / (xs[i + 1] - xs[i])',
              '            return ys[i] + t * (ys[i + 1] - ys[i + 1])', "    raise ValueError('x is outside the table')"],
        bug=4, fix='            return ys[i] + t * (ys[i + 1] - ys[i])', why='The slope is ys[i + 1] − ys[i]; as written it is always 0.',
        pool=lambda r: [
            T('xs = [0, 1, 2], ys = [5, 5, 5], x = 1.5: expect 5', 'flat table', 'interp([0, 1, 2], [5, 5, 5], 1.5)', 5.0, 1e-12),
            T('xs = [0, 1, 2], ys = [0, 10, 20], x = 0: expect 0', 'at the first point', 'interp([0, 1, 2], [0, 10, 20], 0)', 0.0, 1e-12),
            T('xs = [0, 1, 2], ys = [0, 10, 20], x = 0.5: expect 5', 'halfway', 'interp([0, 1, 2], [0, 10, 20], 0.5)', 5.0, 1e-12),
            T('xs = [0, 1, 2], ys = [0, 10, 20], x = 3: expect an error', 'outside the table', 'interp([0, 1, 2], [0, 10, 20], 3)', check='raises'),
            T('xs = [0, 1, 2], ys = [0, 10, 20], x = 2: expect 20', 'at the last point', 'interp([0, 1, 2], [0, 10, 20], 2)', 20.0, 1e-12),
            T('xs = [0, 1, 2], ys = [0, 10, 20], x = 1: expect 10', 'at the middle point', 'interp([0, 1, 2], [0, 10, 20], 1)', 10.0, 1e-12),
            T('xs = [0, 2], ys = [4, 4], x = 1: expect 4', 'flat, two points', 'interp([0, 2], [4, 4], 1)', 4.0, 1e-12),
            T('xs = [1, 2], ys = [7, 9], x = 1: expect 7', 'at the first of two points', 'interp([1, 2], [7, 9], 1)', 7.0, 1e-12),
        ]),
}


def rand_list(m):
    rng = random.Random(12)
    return [rng.random() for _ in range(m)]


def run_test(code, t, params):
    """Run one test against the code as written. Returns (passed, value); an exception fails."""
    ns = {'np': NP, 'math': math, 'rand': rand_list}
    exec('\n'.join(code), ns)
    try:
        v = eval(t['call'].format(**params), ns)
    except Exception as e:  # noqa: BLE001: an error is a failed test
        return False, f'{type(e).__name__}'
    if t['check'] == 'raises':
        return False, v
    if t['check'] == 'finite':
        return math.isfinite(v), v
    if t['check'] == 'nonneg':
        return v >= 0, v
    return abs(v - t['expect']) <= t['tol'], v


def run_raises(code, t, params):
    ns = {'np': NP, 'math': math, 'rand': rand_list}
    exec('\n'.join(code), ns)
    try:
        eval(t['call'].format(**params), ns)
    except Exception:  # noqa: BLE001
        return True
    return False


def outcome(code, t, params):
    if t['check'] == 'raises':
        return run_raises(code, t, params), 'an error'
    return run_test(code, t, params)


def shown(v):
    return v if isinstance(v, str) else g6(v)


def test_part_b(order, fails, results):
    letters = 'ABCD'
    k = fails[0]
    t, (_, v) = order[k], results[k]
    passing = [letters[i] for i in range(4) if i != k]
    return f'Computed: test {letters[k]} returns {shown(v)}' + (f' instead of {g6(t["expect"])}.' if t['check'] == 'close' else '.') + \
        f' Tests {", ".join(passing[:-1])} and {passing[-1]} pass.'


def tests_puzzle(r, variant, key=None):
    key = key or list(FUNCS)[variant % len(FUNCS)]
    F = FUNCS[key]
    params = {'n': r.choice([11, 21, 101, 201]), 'm': r.choice([10_000, 20_000])}
    pool = F['pool'](r)
    fixed = list(F['code'])
    fixed[F['bug']] = F['fix']
    res = [outcome(F['code'], t, params) for t in pool]
    for t in pool:  # the fix makes every test pass: this is what proves the bug line
        assert outcome(fixed, t, params)[0], (key, t['text'])
    fail = [i for i, (ok, _) in enumerate(res) if not ok]
    ok = [i for i, (good, _) in enumerate(res) if good]
    need(len(fail) >= 2 and len(ok) >= 4, 'the pool is too small')
    chosen = [r.choice(fail)] + r.sample(ok, 3)
    r.shuffle(chosen)
    order = [pool[i] for i in chosen]
    results = [res[i] for i in chosen]
    fails = [i for i, (good, _) in enumerate(results) if not good]
    assert len(fails) == 1
    letters = 'ABCD'
    body = F['code'][1:]
    parts = [
        {'label': 'Tests', 'kind': 'line', 'prompt': 'Tap the line with the bug.', 'choices': [{'code': ln.strip()} for ln in body], 'answer': F['bug'] - 1,
         'explanation': f'{F["why"]} Computed: with that line changed to “{F["fix"].strip()}”, every test here passes.'},
        {'label': 'Tests', 'kind': 'pick', 'prompt': 'Which test fails, and so catches the bug?',
         'choices': labels([f'{letters[i]}: {t["short"]}' for i, t in enumerate(order)]), 'answer': fails[0],
         'explanation': test_part_b(order, fails, results)},
    ]
    # Part c: a test that also catches it, from the ones not shown, or the size of a loose test's error.
    rest_fail = [i for i in fail if i not in chosen]
    rest_ok = [i for i in ok if i not in chosen]
    loose = [i for i, t in enumerate(order) if t['check'] == 'close' and results[i][0] and t['tol'] >= 1e-3 and abs(results[i][1] - t['expect']) > 0]
    if loose and variant % 2 == 0:
        i = loose[0]
        t, v = order[i], results[i][1]
        err = abs(v - t['expect'])
        c, a = power_choices(r, err, lo=-16, hi=1)
        parts.append({'label': 'Tests', 'kind': 'pick', 'prompt': f'Test {letters[i]} also runs the buggy line, and passes. About how big is its absolute error?',
                      'choices': c, 'answer': a,
                      'explanation': f'Computed: {g6(v)}, an absolute error of {sci(err)}. That is under its tolerance of {pow10(round(math.log10(t["tol"])))}, so the test passes and hides the bug.'})
    else:
        need(rest_fail and len(rest_ok) >= 2, 'no new tests to offer')
        k = r.choice(rest_fail)
        others = r.sample(rest_ok, min(3, len(rest_ok)))
        opts, ans = shuffle_with_answer(r, [k] + others, 0)
        v = res[k][1]
        parts.append({'label': 'Tests', 'kind': 'pick', 'prompt': 'Which of these new tests would also catch the bug?',
                      'choices': labels([pool[i]['text'].format(**params) for i in opts]), 'answer': ans,
                      'explanation': f'Computed: it returns {shown(v)}' + (f' instead of {g6(pool[k]["expect"])}' if pool[k]['check'] == 'close' else '')
                                     + '; the other new tests pass.'})
    return {
        'concept': 'tests',
        'context': {'kind': 'code', 'title': F['intro'], 'lines': F['code'], 'tests': [f'{letters[i]}. {t["text"].format(**params)}' for i, t in enumerate(order)]},
        'parts': parts,
        'moral': r.choice(['A test only catches what its inputs can reveal and its tolerance can see.',
                           'A passing test proves only what it checked.',
                           'Pick test inputs where the bug cannot hide.']),
    }


def tests(r, variant):
    return tests_puzzle(r, variant)


def w1_wednesday(r, variant):
    F = FUNCS['trapezoid']
    code = F['code']
    ns = {'np': NP}
    exec('\n'.join(code), ns)
    trap_bug = ns['trapezoid']
    tests_ = [
        ('Integrate f(x) = 0 on [0, 1] with n = 1001; expect 0 within 10⁻⁶', lambda: abs(trap_bug(lambda x: 0 * x, 0, 1, 1001) - 0.0) <= 1e-6),
        ('Integrate f(x) = x on [0, 1] with n = 101; expect 0.5 within 10⁻⁶', lambda: abs(trap_bug(lambda x: x, 0, 1, 101) - 0.5) <= 1e-6),
        ('Check the result is a finite number for f(x) = sin(x) on [0, π]', lambda: bool(NP.isfinite(trap_bug(NP.sin, 0, NP.pi, 101)))),
        ('Integrate f(x) = 1 on [0, 1] with n = 1001; expect 1 within 10⁻²', lambda: abs(trap_bug(NP.ones_like, 0, 1, 1001) - 1.0) <= 1e-2),
    ]
    passed = [t() for _, t in tests_]
    catching = [i for i, p in enumerate(passed) if not p]
    assert catching == [1], f'expected only test B to fail, got {catching}'
    fixed = list(code)
    fixed[F['bug']] = F['fix']
    ns2 = {'np': NP}
    exec('\n'.join(fixed), ns2)
    assert abs(ns2['trapezoid'](lambda x: x, 0, 1, 101) - 0.5) <= 1e-12, 'the fix makes test B pass'
    got_b = trap_bug(lambda x: x, 0, 1, 101)
    got_d = trap_bug(NP.ones_like, 0, 1, 1001)
    err_d = abs(got_d - 1.0)
    exps_d = [-3, -6, -9, -12]
    d_idx = pick_power(err_d, exps_d)
    return {
        'concept': 'tests',
        'context': {'kind': 'code', 'title': FUNCS['trapezoid']['intro'],  # the same wording as the trapezoid scenario
                    'lines': code, 'tests': [f'{"ABCD"[i]}. {name}' for i, (name, _) in enumerate(tests_)]},
        'parts': [
            {'label': 'Tests', 'kind': 'line', 'prompt': 'Tap the line with the bug.',
             'choices': [{'code': c} for c in ['x = np.linspace(a, b, n)', 'h = (b - a) / n', 'y = f(x)', 'return h * (...)']], 'answer': 1,
             'explanation': 'n points make n − 1 intervals, so h should be (b − a) / (n − 1).'},
            {'label': 'Tests', 'kind': 'pick', 'prompt': 'Which test fails, and so catches the bug?',
             'choices': labels(['A: f = 0', 'B: f = x', 'C: finite result', 'D: f = 1, loose tolerance']), 'answer': 1,
             'explanation': f'Computed: test B returns {got_b:.6f} instead of 0.5. Test A passes because any step size times zero is zero; test C only checks the answer is a number.'},
            {'label': 'Tests', 'kind': 'pick', 'prompt': 'Test D also exercises the bug. About how big is its absolute error?',
             'choices': labels([pow10(e) for e in exps_d]), 'answer': d_idx,
             'explanation': f'Computed: {got_d:.6f}, an absolute error of {sci(err_d)}. That is under the 10⁻² tolerance, so the test passes and hides the bug.'},
        ],
        'moral': 'A test only catches what its inputs can reveal and its tolerance can see.',
    }


# ================================================================ Thursday: order of accuracy
PI = math.pi
ORDINAL = {1: 'first', 2: 'second', 3: 'third', 4: 'fourth'}
ROUNDOFF = 1e-10  # errors below this are roundoff, not discretization

POISSON_OK = [
    ('u = sin(πx)', 'f = π² sin(πx)', lambda x: math.sin(PI * x), lambda x: PI ** 2 * math.sin(PI * x)),
    ('u = sin(2πx)', 'f = 4π² sin(2πx)', lambda x: math.sin(2 * PI * x), lambda x: 4 * PI ** 2 * math.sin(2 * PI * x)),
    ('u = x(1 − x)eˣ', 'f = x(x + 3)eˣ', lambda x: x * (1 - x) * math.exp(x), lambda x: x * (x + 3) * math.exp(x)),
]
POISSON_BAD = [
    ('u = x(1 − x)', 'f = 2', lambda x: x * (1 - x), lambda x: 2.0),
    ('u = x(1 − x²)', 'f = 6x', lambda x: x * (1 - x * x), lambda x: 6 * x),
]
POISSON_BUGS = {
    'shift': 'the source term was evaluated half a cell to the right of each grid point',
    'scale': 'the matrix was scaled with h = 1/(N + 1) instead of 1/N',
}

ODE_PROBLEMS = [
    ('y′ = −y, y(0) = 1', lambda t, y: -y, 1.0, math.exp(-1)),
    ('y′ = −2ty, y(0) = 1', lambda t, y: -2 * t * y, 1.0, math.exp(-1)),
    ('y′ = y cos t, y(0) = 1', lambda t, y: y * math.cos(t), 1.0, math.exp(math.sin(1))),
    ('y′ = y(1 − y), y(0) = 0.5', lambda t, y: y * (1 - y), 0.5, 1 / (1 + math.exp(-1))),
]
ODE_METHODS = [('forward Euler', 'euler', 1), ('Heun’s method', 'heun', 2), ('the midpoint method', 'midpoint', 2), ('classical Runge–Kutta (RK4)', 'rk4', 4)]
ODE_BUGS = {'heun': 'the corrector step reused the starting slope instead of the slope at the predicted point',
            'rk4': 'the third stage was built from the first slope k₁ instead of k₂'}
ODE_BAD = {1: ('y′ = 3, y(0) = 0', lambda t, y: 3.0, 0.0, 3.0), 2: ('y′ = 2t, y(0) = 0', lambda t, y: 2 * t, 0.0, 1.0),
           4: ('y′ = 3t², y(0) = 0', lambda t, y: 3 * t * t, 0.0, 1.0)}

QUAD_PROBLEMS = [
    ('eˣ on [0, 1]', math.exp, 0.0, 1.0, math.e - 1),
    ('sin x on [0, π]', math.sin, 0.0, PI, 2.0),
    ('1/(1 + x²) on [0, 1]', lambda x: 1 / (1 + x * x), 0.0, 1.0, PI / 4),
    ('√(1 + x) on [0, 3]', lambda x: math.sqrt(1 + x), 0.0, 3.0, 14 / 3),
]
QUAD_METHODS = [('the composite trapezoid rule', 'trapezoid', 2), ('the composite midpoint rule', 'midpoint', 2), ('composite Simpson’s rule', 'simpson', 4)]
QUAD_BUGS = {'trapezoid': ('trap', 'the two end points got weight 1 instead of 1/2'), 'simpson': ('simpson', 'the weights 4 and 2 were swapped')}
QUAD_BAD = {'trapezoid': ('cos x on [0, 2π]', math.cos, 0.0, 2 * PI, 0.0), 'midpoint': ('2x + 1 on [0, 1]', lambda x: 2 * x + 1, 0.0, 1.0, 2.0),
            'simpson': ('x³ on [0, 2]', lambda x: x ** 3, 0.0, 2.0, 4.0)}

FD_PROBLEMS = [
    ('sin x at x = 1', math.sin, 1.0, math.cos(1)),
    ('eˣ at x = 0.5', math.exp, 0.5, math.exp(0.5)),
    ('ln x at x = 2', math.log, 2.0, 0.5),
    ('1/x at x = 1', lambda x: 1 / x, 1.0, -1.0),
]


def clean_orders(errs):
    ps = N.orders(errs)
    k = round(sum(ps) / len(ps))
    need(k >= 1 and all(abs(p - k) <= 0.15 for p in ps), f'orders {ps} are not clean')
    return ps, k


def order_parts(r, claimed, errs, case, fixed_orders=None, bug_text='', bad_word='test problem', bad_why=''):
    """The three questions about a convergence table, for a correct code, a buggy one, or a test
    problem the method solves exactly."""
    verdicts = ['Yes', 'No, something in the code is wrong', f'No, the {bad_word} was a bad choice']
    claim = f'Does the code pass verification of its {ORDINAL[claimed]}-order claim?'
    if case == 'bad':
        assert max(errs) < ROUNDOFF, errs
        need(max(errs) > 0, 'the errors are exactly zero')
        c, a = power_choices(r, max(errs), lo=-18, hi=-3)
        return [
            {'label': 'Order', 'kind': 'pick', 'prompt': 'About how big is the largest absolute error in the table?', 'choices': c, 'answer': a,
             'explanation': f'Computed: the largest is {sci(max(errs))}, roundoff level.'},
            {'label': 'Order', 'kind': 'pick', 'prompt': 'Can this study measure the order of accuracy?',
             'choices': labels(['Yes: halving h barely changes the error, so the order is about 0', 'No: the errors are already at roundoff, so their ratios mean nothing',
                                'Yes: the errors are tiny, so the order is high']), 'answer': 1,
             'explanation': f'Computed: every error is below {sci(ROUNDOFF)}. {bad_why}'},
            {'label': 'Order', 'kind': 'pick', 'prompt': claim, 'choices': labels(verdicts), 'answer': 2,
             'explanation': f'Computed: the errors stay at roundoff whatever h is. {bad_why} Pick a {bad_word} the method cannot solve exactly.'},
        ]
    ps, k = clean_orders(errs)
    rs = N.ratios(errs)
    if case == 'ok':
        assert k == claimed, (k, claimed)
    else:
        need(k < claimed, 'the bug cannot show on this problem')  # e.g. end-point weights when f is 0 at both ends
        assert fixed_orders and all(abs(p - claimed) <= 0.15 for p in fixed_orders), fixed_orders
    factors = ['1 (no change)', '2', '4', '8'] if k <= 3 else ['2', '4', '8', '16']
    orders_ = ['1', '2', '3', '4']
    parts = [
        {'label': 'Order', 'kind': 'pick', 'prompt': 'Each time h is halved, the error shrinks by about what factor?', 'choices': labels(factors), 'answer': factors.index(str(2 ** k)),
         'explanation': 'Computed ratios: ' + ', '.join(f'{x:.2f}' for x in rs) + '.'},
        {'label': 'Order', 'kind': 'pick', 'prompt': 'What is the observed order of accuracy?', 'choices': labels(orders_), 'answer': k - 1,
         'explanation': 'Observed order = log₂(error ratio). Computed: ' + ', '.join(f'{p:.2f}' for p in ps) + '.'},
    ]
    if case == 'ok':
        parts.append({'label': 'Order', 'kind': 'pick', 'prompt': claim, 'choices': labels(verdicts), 'answer': 0,
                      'explanation': f'Computed: observed order {k}, as claimed, on a {bad_word} the method does not solve exactly.'})
    else:
        parts.append({'label': 'Order', 'kind': 'pick', 'prompt': claim, 'choices': labels(verdicts), 'answer': 1,
                      'explanation': f'A smooth {bad_word} should show order {claimed}. Order {k} points to a bug: here {bug_text}. '
                                     'With the fix, the computed orders are ' + ', '.join(f'{p:.2f}' for p in fixed_orders) + '.'})
    return parts


def table(head, rows):
    return {'head': head, 'rows': rows}


def order_poisson(r, case, Ns=None):
    Ns = Ns or r.choice([[10, 20, 40, 80], [8, 16, 32, 64], [16, 32, 64, 128]])
    bug = r.choice(list(POISSON_BUGS)) if case == 'bug' else None
    uname, fname, u, f = r.choice(POISSON_BAD if case == 'bad' else POISSON_OK)
    errs = [N.poisson_error(n, u, f, bug) for n in Ns]
    fixed = N.orders([N.poisson_error(n, u, f) for n in Ns]) if bug else None
    parts = order_parts(r, 2, errs, case, fixed, POISSON_BUGS.get(bug, ''), 'manufactured solution',
                        'The 3-point stencil is exact for polynomials up to degree 3, so a polynomial like this one is reproduced to roundoff.')
    return {
        'context': {'kind': 'table',
                    'title': 'A solver for −u″ = f on [0, 1], with u = 0 at both ends, uses the standard 3-point stencil on a grid of spacing h and claims '
                             f'second-order accuracy. To verify it, the team manufactured a solution: they chose {uname}, so {fname}, and measured the '
                             'maximum absolute error at the grid points as h is halved.',
                    'table': table(['h', 'max abs error'], [[f'1/{n}', sci(e, 3)] for n, e in zip(Ns, errs)])},
        'parts': parts,
    }


def order_ode(r, case):
    name, method, claimed = r.choice([m for m in ODE_METHODS if m[1] in ODE_BUGS] if case == 'bug' else ODE_METHODS)
    ns = r.choice([[10, 20, 40, 80], [8, 16, 32, 64], [5, 10, 20, 40]])
    bug = method if case == 'bug' else None
    if case == 'bad':
        pname, F, y0, exact = ODE_BAD[claimed]
    else:
        pname, F, y0, exact = r.choice(ODE_PROBLEMS)
    errs = [abs(N.ode_solve(method, F, 0.0, y0, 1.0, n, bug) - exact) for n in ns]
    fixed = N.orders([abs(N.ode_solve(method, F, 0.0, y0, 1.0, n) - exact) for n in ns]) if bug else None
    if case != 'bad':
        need(min(errs) > ROUNDOFF, 'errors reach roundoff')
    parts = order_parts(r, claimed, errs, case, fixed, ODE_BUGS.get(method, ''), 'test problem',
                        f'{name[0].upper() + name[1:]} is exact when the solution is a polynomial of degree up to {claimed}, as here.')
    return {
        'context': {'kind': 'table',
                    'title': f'A code solves {pname} from t = 0 to t = 1 with {name}, which claims order {claimed}, in steps of size h. '
                             'The team compares y(1) with the exact solution and records the absolute error as h is halved.',
                    'table': table(['h', 'abs error at t = 1'], [[f'1/{n}', sci(e, 3)] for n, e in zip(ns, errs)])},
        'parts': parts,
    }


def order_quad(r, case):
    name, method, claimed = r.choice([m for m in QUAD_METHODS if m[1] in QUAD_BUGS] if case == 'bug' else QUAD_METHODS)
    ns = r.choice([[4, 8, 16, 32], [8, 16, 32, 64], [10, 20, 40, 80]])
    bug = QUAD_BUGS[method][0] if case == 'bug' else None
    pname, f, a, b, exact = QUAD_BAD[method] if case == 'bad' else r.choice(QUAD_PROBLEMS)
    errs = [abs(N.quad(method, f, a, b, n, bug) - exact) for n in ns]
    fixed = N.orders([abs(N.quad(method, f, a, b, n) - exact) for n in ns]) if bug else None
    why = ('The trapezoid rule on a smooth periodic function over a whole period is exact to roundoff for any but the coarsest grid.' if method == 'trapezoid'
           else f'{name[0].upper() + name[1:]} is exact for polynomials up to degree {"3" if method == "simpson" else "1"}, as here.')
    parts = order_parts(r, claimed, errs, case, fixed, QUAD_BUGS.get(method, (None, ''))[1], 'test problem', why)
    return {
        'context': {'kind': 'table',
                    'title': f'A code integrates {pname} with {name}, which claims order {claimed}, on n panels of width h = (b − a)/n. '
                             'The team compares with the exact integral and records the absolute error as n doubles (so h halves).',
                    'table': table(['n', 'abs error'], [[str(n), sci(e, 3)] for n, e in zip(ns, errs)])},
        'parts': parts,
    }


def order_fd(r, case):
    hs = r.choice([[0.1, 0.05, 0.025, 0.0125], [0.2, 0.1, 0.05, 0.025], [0.08, 0.04, 0.02, 0.01]])
    if case == 'bad':
        pname, f, x, exact = 'x² at x = 3', lambda x: x * x, 3.0, 6.0
    else:
        pname, f, x, exact = r.choice(FD_PROBLEMS)
    kind = 'forward' if case == 'bug' else 'central'
    errs = [abs(N.derivative(kind, f, x, h) - exact) for h in hs]
    fixed = N.orders([abs(N.derivative('central', f, x, h) - exact) for h in hs]) if case == 'bug' else None
    parts = order_parts(r, 2, errs, case, fixed, 'the code used the one-sided difference (f(x + h) − f(x))/h instead of the central one', 'test problem',
                        'The central difference is exact for quadratics, so only roundoff is left.')
    return {
        'context': {'kind': 'table',
                    'title': f'A code approximates the derivative of {pname} with the central difference (f(x + h) − f(x − h))/(2h), which claims '
                             'second-order accuracy. The team compares with the exact derivative and records the absolute error as h is halved.',
                    'table': table(['h', 'abs error'], [[f'{h:g}', sci(e, 3)] for h, e in zip(hs, errs)])},
        'parts': parts,
    }


ORDER_KINDS = [order_poisson, order_ode, order_quad, order_fd]
ORDER_CASES = ['bug', 'ok', 'bug', 'bad', 'ok', 'bug']


def order(r, variant):
    f = ORDER_KINDS[variant % 4]
    case = ORDER_CASES[(variant // 4 + variant) % len(ORDER_CASES)]
    p = f(r, case)
    p.update(concept='order', moral=r.choice(['Small errors are not enough. Watch how fast they shrink.',
                                              'The order you observe is the order you have, whatever the method promises.',
                                              'A test problem the method solves exactly cannot test the method.' if case == 'bad' else
                                              'A convergence study checks the code against its own mathematics.']))
    return p


def w1_thursday(r, variant):
    Ns = [10, 20, 40, 80]
    u, f = POISSON_OK[0][2], POISSON_OK[0][3]
    errs = [N.poisson_error(n, u, f, 'shift') for n in Ns]
    orders_ = N.orders(errs)
    ratios_ = N.ratios(errs)
    good_orders = [math.log2(N.poisson_error(n, u, f) / N.poisson_error(2 * n, u, f)) for n in Ns[:3]]
    assert all(abs(p - 1) < 0.1 for p in orders_), orders_
    assert all(abs(p - 2) < 0.1 for p in good_orders), good_orders
    assert all(1.8 < x < 2.2 for x in ratios_)
    return {
        'concept': 'order',
        'context': {'kind': 'table',
                    'title': 'A solver for −u″ = f on [0, 1] uses the standard 3-point stencil and claims second-order accuracy. '
                             'To verify it, the team manufactured a solution: they chose u = sin(πx), so f = π² sin(πx), '
                             'and measured the maximum absolute error at the grid points as the grid spacing h is halved.',
                    'table': table(['h', 'max abs error'], [[f'1/{n}', sci(e, 3)] for n, e in zip(Ns, errs)])},
        'parts': [
            {'label': 'Order', 'kind': 'pick', 'prompt': 'Each time h is halved, the error shrinks by about what factor?',
             'choices': labels(['1 (no change)', '2', '4', '8']), 'answer': 1,
             'explanation': 'Computed ratios: ' + ', '.join(f'{x:.2f}' for x in ratios_) + '.'},
            {'label': 'Order', 'kind': 'pick', 'prompt': 'So the observed order of accuracy is about:', 'solo': False,
             'choices': labels(['1', '2', '3', '4']), 'answer': 0,
             'explanation': 'Observed order = log₂(error ratio). Computed: ' + ', '.join(f'{p:.2f}' for p in orders_) + '.'},
            {'label': 'Order', 'kind': 'pick', 'prompt': 'Does the code pass verification of its second-order claim?',
             'choices': labels(['Yes', 'No, something in the code is wrong', 'No, the manufactured solution was a bad choice']), 'answer': 1,
             'explanation': 'A smooth manufactured solution should show order 2. Order 1 points to a bug: here the source term was '
                            'evaluated half a cell off. With the fix, the computed orders are ' + ', '.join(f'{p:.2f}' for p in good_orders) + '.'},
        ],
        'moral': 'Small errors are not enough. Watch how fast they shrink.',
    }


# ================================================================ Friday: validation
# A verified model against "measurements". The measurements are always synthetic: a fuller model,
# computed to high accuracy, and the object text says so. The object shows a short table of the
# model and the measurement at a few points (issue #1: the questions need data to compare), and
# err(x) is the model's percent error relative to the measurement, |model/measured − 1| × 100.
def sig4(v):
    """Four significant figures, with thousands separators and never e-notation."""
    if v == 0:
        return '0'
    digits = 3 - math.floor(math.log10(abs(v)))
    if digits > 0:
        return f'{v:,.{digits}f}'
    return f'{round(v, digits):,.0f}'


def unsig(text):
    return float(text.replace(',', ''))


def pendulum_case(r):
    L, g = 1.0, 9.81
    T0 = 2 * math.pi * math.sqrt(L / g)
    return dict(
        title='A pendulum code uses the small-angle model, period T = 2π√(L/g), for a 1 m pendulum with g = 9.81 m/s². The code passes every verification test. '
              'The table compares it with careful measurements of a nearly frictionless pendulum released from different angles.',
        note='The “measurements” here are synthetic: the exact period of an ideal pendulum, computed to 30 digits.',
        model=lambda d: T0, measured=lambda d: T0 * N.pendulum_ratio(d),
        qunit=' s',
        head=['Release angle', 'Model period (s)', 'Measured period (s)'],
        lo=0.5, hi=170, unit=lambda x: f'{x:g}°',
        fmt=lambda x: f'{round(x):d}',
        at=lambda x: f'Released from {x:g}°',
        quantity='the measured period', direction='up',
        cross=lambda L: f'Past about what release angle does the model miss by more than {L:g}%?',
        lows=[5, 8, 10, 12, 15, 30, 40], highs=[60, 75, 90, 120, 135, 150],
        why='The code is right; the model’s range of validity ends there.',
        model_word='the model')


def fall_case(r):
    vt = r.choice([9, 20, 30, 45, 60])
    g = 9.81
    return dict(
        title=f'A code predicts the speed of a dropped ball with no air resistance: v = gt, where t is the time since release and g = 9.81 m/s². The code passes every verification test. '
              f'The table compares it with measured speeds of a ball whose terminal speed (the top speed air drag allows) is {vt} m/s.',
        note='The “measurements” here are synthetic: the exact solution of the fall with quadratic air drag, v = vₜ tanh(gt/vₜ).',
        model=lambda t: g * t, measured=lambda t: vt * math.tanh(g * t / vt),
        qunit=' m/s',
        head=['Time (s)', 'Model speed (m/s)', 'Measured speed (m/s)'],
        lo=0.01, hi=60, unit=lambda x: f'{x:g} s',
        fmt=lambda x: f'{x:.2g}',
        at=lambda x: f'At t = {x:g} s after release',
        quantity='the measured speed', direction='up',
        cross=lambda L: f'After about what time does the model miss by more than {L:g}%?',
        lows=[0.1, 0.2, 0.3, 0.5, 1], highs=[5, 8, 10, 15, 20],
        why='The no-drag model is valid only while the ball is slow compared with its terminal speed.',
        model_word='the model')


def growth_case(r):
    N0 = r.choice([1000, 2000, 5000])
    K = r.choice([1_000_000, 2_000_000, 5_000_000])
    rate = r.choice([0.3, 0.4, 0.5, 0.7])
    return dict(
        title=f'A code models a yeast culture growing exponentially, N = N₀e^(rt), with t in hours, N₀ = {N0:,} cells per mL and r = {rate:g} per hour. '
              'The code passes every verification test. The table compares it with measured cell counts.',
        note=f'The “measurements” here are synthetic: logistic growth with the same N₀ and r, levelling off at {K:,} cells per mL.',
        model=lambda t: N0 * math.exp(rate * t), measured=lambda t: K * N0 * math.exp(rate * t) / (K + N0 * (math.exp(rate * t) - 1)),
        qunit=' cells per mL',
        head=['Time (hours)', 'Model (cells per mL)', 'Measured (cells per mL)'],
        lo=0.01, hi=60, unit=lambda x: f'{x:g} hours',
        fmt=lambda x: f'{x:.2g}',
        at=lambda x: f'At t = {x:g} hours',
        quantity='the measured count', direction='up',
        cross=lambda L: f'After about how many hours does the model miss by more than {L:g}%?',
        lows=[1, 2, 3, 4], highs=[12, 15, 18, 20, 24],
        why='Exponential growth is valid only while the culture is far below the level where it runs out of room and food.',
        model_word='the model')


GASES = [('carbon dioxide', 3.640, 0.04267), ('methane', 2.283, 0.04278), ('ammonia', 4.225, 0.0371)]


def gas_case(r):
    name, a, b = r.choice(GASES)
    R, T = 0.083145, 300.0
    return dict(
        title=f'A code uses the ideal gas law, P = RT/V, for {name} at 300 K, where V is the molar volume (liters per mole). The code passes every '
              'verification test. The table compares it with measured pressures at different molar volumes.',
        note=f'The “measurements” here are synthetic: the van der Waals equation for {name}, with textbook constants a = {a} bar·L²/mol² and b = {b} L/mol.',
        model=lambda V: R * T / V, measured=lambda V: R * T / (V - b) - a / V ** 2,
        qunit=' bar',
        head=['Molar volume (L/mol)', 'Ideal gas law (bar)', 'Measured (bar)'],
        lo=0.3, hi=50, unit=lambda x: f'{x:g} L/mol',
        fmt=lambda x: f'{x:.2g}',
        at=lambda x: f'At a molar volume of {x:g} L/mol (about {R * T / x:.2g} bar)',
        quantity='the measured pressure', direction='down',
        cross=lambda L: f'Below about what molar volume does the ideal gas law miss by more than {L:g}%?',
        lows=[25, 10, 5], highs=[0.3, 0.5, 1],
        why='The ideal gas law is valid only while the molecules are far apart.',
        model_word='the ideal gas law')


def with_err(case):
    case['err'] = lambda x: abs(case['model'](x) / case['measured'](x) - 1) * 100
    return case


def direction_word(case, x):
    return 'short by' if case['model'](x) < case['measured'](x) else 'over by'


BETWEEN_ROWS = 'It happens between two rows of the table, so pick the choice that falls between them.'


def validation_table(r, case, low, high, th, cvals):
    """The rows: part a's point, part b's point, and two points that bracket the crossing so that
    exactly one of part c's choices lies between them, plus sometimes one more point. Rows run from
    the safe end (where the model holds) to the far end. Every check is redone on the rounded
    numbers the player sees."""
    up = case['direction'] == 'up'
    below = th * r.choice([0.55, 0.65, 0.75])
    above = below * r.choice([1.6, 1.9, 2.2])
    need(above > th * 1.15 and below < th / 1.15, 'the bracket is too tight around the crossing')
    xs = {low, high, float(case['fmt'](below)), float(case['fmt'](above))}
    if r.random() < 0.5:
        xs.add(float(case['fmt'](math.sqrt(above * high))))
    xs = sorted((x for x in xs if case['lo'] < x < case['hi']), reverse=not up)
    need(len(xs) >= 4 and len(xs) == len(set(case['fmt'](x) for x in xs)), 'rows collide after rounding')
    rows = [[case['unit'](x), sig4(case['model'](x)), sig4(case['measured'](x))] for x in xs]
    shown_err = [abs(unsig(m) / unsig(meas) - 1) * 100 for _, m, meas in rows]
    return xs, rows, shown_err


def validation_puzzle(r, case, low, high, L):
    err = case['err']
    xs = [case['lo'] * (case['hi'] / case['lo']) ** (i / 200) for i in range(201)]
    es = [err(x) for x in xs]
    up = case['direction'] == 'up'
    assert all((e2 > e1) == up for e1, e2 in zip(es, es[1:])), 'the error must change monotonically over the range'
    e_lo, e_hi = err(low), err(high)
    need(max(e_lo, L) / min(e_lo, L) >= 1.5, 'part a is too close to the line')
    need((e_hi > L) and (e_hi / L >= 3), 'part b must be well past the line')
    within = e_lo <= L
    cb, ab = pct_choices(r, e_hi)
    g = (lambda x: err(x) - L) if up else (lambda x: L - err(x))
    th = N.threshold(g, case['lo'], case['hi'])
    vals, ac = threshold_choices(r, th, case['fmt'], lo=case['lo'], hi=case['hi'])
    rx, rows, shown = validation_table(r, case, low, high, th, vals)
    # The rounded table gives the same answers as the exact computation.
    sa, sb = shown[rx.index(low)], shown[rx.index(high)]
    assert (sa <= L) == within and max(sa, L) / min(sa, L) >= 1.3, 'rounding changes part a'
    assert abs(math.log10(sb / e_hi)) < 0.01, 'rounding changes part b'
    cross = [i for i in range(len(rx) - 1) if (shown[i] <= L) != (shown[i + 1] <= L)]
    assert len(cross) == 1, 'the table must cross the line exactly once'
    i = cross[0]
    lo_x, hi_x = sorted([rx[i], rx[i + 1]])
    inside = [k for k, v in enumerate(vals) if lo_x < v < hi_x]
    need(inside == [ac], 'exactly one of part c’s choices must lie between the bracketing rows')
    ctx_model = lambda x: sig4(case['model'](x)) + case['qunit']  # noqa: E731
    ctx_meas = lambda x: sig4(case['measured'](x)) + case['qunit']  # noqa: E731
    yn = labels(['Yes', 'No'])
    parts = [
        {'label': 'Validation', 'kind': 'yesno', 'prompt': f'{case["at"](low)}, does {case["model_word"]} match {case["quantity"]} to within {L:g}%?',
         'choices': yn, 'answer': 0 if within else 1,
         'explanation': f'Computed: {ctx_model(low)} against {ctx_meas(low)}, so {case["model_word"]} is {direction_word(case, low)} {pct(e_lo)}.'},
        {'label': 'Validation', 'kind': 'pick', 'prompt': f'{case["at"](high)}, about how far off is {case["model_word"]}, relative to {case["quantity"]}?',
         'choices': cb, 'answer': ab,
         'explanation': f'Computed: {ctx_model(high)} against {ctx_meas(high)}, so {case["model_word"]} is {direction_word(case, high)} {pct(e_hi)} of the measurement.'},
        # The choices need not be the table's own rows: the crossing lies between two rows, and only
        # one choice falls between them. The question says so (VnVFables issue #15).
        {'label': 'Validation', 'kind': 'pick', 'prompt': f'{case["cross"](L)} {BETWEEN_ROWS}', 'choices': labels([case['unit'](v) for v in vals]), 'answer': ac,
         'explanation': f'Computed: the error is {pct(err(rx[i]))} at {rows[i][0]} and {pct(err(rx[i + 1]))} at {rows[i + 1][0]}, and it reaches {L:g}% at {case["unit"](float(f"{th:.3g}"))}. {case["why"]}'},
    ]
    return parts, {'head': case['head'], 'rows': rows}


def validation(r, variant):
    case = with_err([pendulum_case, fall_case, growth_case, gas_case][variant % 4](r))
    L = r.choice([1, 2, 5])
    high = r.choice(case['highs'])
    # Part a: a point on one side of the line or the other, about half the time each.
    up = case['direction'] == 'up'
    g = (lambda x: case['err'](x) - L) if up else (lambda x: L - case['err'](x))
    th = N.threshold(g, case['lo'], case['hi'])
    inside = r.random() < 0.55
    m = r.choice([0.3, 0.5]) if inside == up else r.choice([1.6, 2])
    low = float(case['fmt'](th * m))
    need(case['lo'] < low < case['hi'], 'part a is out of range')
    need((low < high / 1.4) if up else (low > high * 1.4), 'part a must sit nearer the safe end than part b')
    parts, tbl = validation_puzzle(r, case, low, high, L)
    return {'concept': 'validation', 'context': {'kind': 'table', 'title': case['title'], 'note': case['note'], 'table': tbl}, 'parts': parts,
            'moral': r.choice(['A verified code is only valid inside the range where its model was checked against reality.',
                               'Every model has a range of validity. Find its edge before you trust it.',
                               'Verification says the code is right; validation says where the model is.'])}


def w1_friday(r, variant):
    # The handoff's seed puzzle, with the measurements shown (issue #1) and every percentage taken
    # relative to the measured period, as the questions say. The prototype measured from the model's
    # period, so it said 18.0% and 22.8°; relative to the measurement they are 15.3% and 22.9°.
    case = pendulum_case(r)
    T0 = case['model'](0)
    def err(deg):
        return (1 - T0 / case['measured'](deg)) * 100
    err10, err90 = err(10), err(90)
    thresh = N.threshold(lambda d: err(d) - 1, 1, 90)
    pct_choices_ = [0.2, 2, 20, 200]
    a_idx = min(range(4), key=lambda i: abs(math.log10(err90) - math.log10(pct_choices_[i])))
    assert a_idx == 2 and 10 < err90 < 40
    ang_choices = [5, 23, 60, 120]
    c_idx = min(range(4), key=lambda i: abs(thresh - ang_choices[i]))
    assert c_idx == 1 and abs(thresh - 23) < 1
    assert err10 < 1
    angles = [10, 30, 60, 90]
    rows = [[f'{d}°', sig4(T0), sig4(case['measured'](d))] for d in angles]
    shown = [(1 - unsig(m) / unsig(meas)) * 100 for _, m, meas in rows]
    assert shown[0] < 1 < shown[1], 'the 1% line falls between 10° and 30°'
    assert [a for a in ang_choices if 10 < a < 30] == [23], 'only one angle choice lies between 10° and 30°'
    assert abs(shown[3] - err90) < 0.1
    return {
        'concept': 'validation',
        'context': {'kind': 'table', 'title': case['title'], 'note': case['note'], 'table': {'head': case['head'], 'rows': rows}},
        'parts': [
            {'label': 'Validation', 'kind': 'yesno', 'prompt': 'Released from 10°, does the model match the measured period to within 1%?',
             'choices': labels(['Yes', 'No']), 'answer': 0,
             'explanation': f'Computed: {rows[0][1]} s against {rows[0][2]} s, so the model is short by {pct(err10)}.'},
            {'label': 'Validation', 'kind': 'pick', 'prompt': 'Released from 90°, about how far off is the model, relative to the measured period?',
             'choices': labels([pct_label(v) for v in pct_choices_]), 'answer': a_idx,
             'explanation': f'Computed: {rows[3][1]} s against {rows[3][2]} s, so the model is short by {pct(err90)} of the measurement.'},
            {'label': 'Validation', 'kind': 'pick', 'prompt': f'Past about what release angle does the model miss by more than 1%? {BETWEEN_ROWS}',
             'choices': labels([f'{a}°' for a in ang_choices]), 'answer': c_idx,
             'explanation': f'Computed: the error is {pct(err10)} at 10° and {pct(err(30))} at 30°, and it reaches 1% at {thresh:.1f}°. '
                            'The code is right; the model’s range of validity ends there.'},
        ],
        'moral': 'A verified code is only valid inside the range where its model was checked against reality.',
    }


# ================================================================ Saturday: provenance
FIELDS = [
    ('numpy', 'numpy in lockfile', 'numpy', ['1.26.4', '2.0.1', '2.1.3', '2.2.0'], 'numpy version'),
    ('python', 'Python in lockfile', 'Python', ['3.11.9', '3.12.4', '3.13.0'], 'Python version'),
    ('data', 'input data file', 'data file', ['survey_v1.csv', 'survey_v2.csv', 'survey_v3.csv'], 'data file'),
    ('tol', 'solver tolerance in config', 'solver tolerance', ['10⁻⁶', '10⁻⁸', '10⁻¹⁰'], 'solver tolerance'),
]
NEEDS = {'seed': ('seed logged', 'the average of 10,000 random samples', 'the random seed was not recorded', 'random seed', 'the 10,000 samples cannot be redrawn'),
         'threads': ('threads logged', 'a parallel sum over 1,000,000 values (its last digits depend on how many threads split the sum)',
                     'the thread count was not recorded', 'thread count', 'the order of the sum, and so its last digits, cannot be repeated')}


def hexid(r):
    return ''.join(r.choice('0123456789abcdef') for _ in range(7))


def candidates(history, stamp, key):
    """The rule: a figure made on a date can only come from a commit made on or before that date, and only
    if that commit's recorded environment matches the stamp."""
    return [h for h in history if h['date'] <= stamp['date'] and h[key] == stamp[key]]


def provenance(r, variant):
    key, head, word, values, attr = r.choice(FIELDS)
    need_key = r.choice(list(NEEDS))
    flag_head, what, missing, noun, short = NEEDS[need_key]
    n = r.choice([3, 4])
    month = r.randint(1, 9)
    day = r.randint(1, 6)
    dates = [f'2026-{month:02d}-{day + 7 * i:02d}' for i in range(n)]
    vals = sorted(r.choices(values[:3], k=n), key=values.index)
    flags = [r.random() < 0.4 for _ in range(n)]
    history = [{'commit': hexid(r), 'date': d, key: v, 'flag': f} for d, v, f in zip(dates, vals, flags)]
    none_case = variant % 5 == 3
    if none_case:  # a version no commit on or before the date has
        stamp_date = dates[r.randrange(1, n)][:8] + f'{int(dates[0][8:]) + r.randint(1, 6) + 7 * r.randrange(0, n - 1):02d}'
        later = [v for v in values if v not in {h[key] for h in history if h['date'] <= stamp_date}]
        need(later, 'no version to stamp')
        stamp = {'date': stamp_date, key: r.choice(later)}
    else:
        pick = r.randrange(n)
        stamp = {'date': dates[pick][:8] + f'{int(dates[pick][8:]) + r.randint(1, 6):02d}', key: history[pick][key]}
    need(stamp['date'] < f'2026-{month:02d}-{day + 7 * n:02d}' or True, '')
    cands = candidates(history, stamp, key)
    need(len(cands) == (0 if none_case else 1), 'the rule does not give a unique answer')
    # Every other commit is ruled out by the date, the environment, or both; need at least one of each kind to make it a puzzle.
    reasons = {h['commit']: ('date' if h['date'] > stamp['date'] else '') + ('env' if h[key] != stamp[key] else '') for h in history if h not in cands}
    need(none_case or ('date' in reasons.values() or 'dateenv' in reasons.values()) and any('env' in v for v in reasons.values()), 'too easy')
    fig = r.choice(['Figure 2', 'Figure 3', 'Figure 4', 'Table 2'])
    choices = [h['commit'] for h in history] + ['None of these commits']
    answer = len(history) if none_case else history.index(cands[0])
    expl_parts = []
    for h in history:
        if h in cands:
            continue
        why = []
        if h['date'] > stamp['date']:
            why.append(f'did not exist yet on {stamp["date"]}')
        if h[key] != stamp[key]:
            why.append(f'has {word} {h[key]}')
        expl_parts.append(f'{h["commit"]} {" and ".join(why)}')
    a_expl = 'Computed by the rule (made on or before the stamp’s date, with the same ' + word + '): ' + '; '.join(expl_parts) + '. ' + \
        (f'No commit fits: {fig} came from code or an environment that was never committed.' if none_case else f'Only {cands[0]["commit"]} fits both.')
    parts = [{'label': 'Provenance', 'kind': 'pick', 'prompt': f'Which commit could have produced {fig}?', 'choices': labels(choices), 'answer': answer,
              'explanation': a_expl}]
    regen_opts = ['Yes: the commit and its environment are known', f'No: {missing}', 'No: no commit matches, so what made it is unknown']
    if none_case:
        ra = 2
        rex = f'Computed by the rule: no commit fits, so there is no code to rerun.'
    else:
        ok = cands[0]['flag']
        ra = 0 if ok else 1
        rex = f'Computed: at {cands[0]["commit"]} the {noun} {"was" if ok else "was not"} logged' + \
              (f'; with the commit, environment and {noun} known, a rerun repeats it exactly.' if ok else
               f', so {short}. A rerun can be checked for consistency, but not for identity.')
    parts.append({'label': 'Provenance', 'kind': 'pick', 'prompt': f'Can you regenerate {fig} exactly, bit for bit?', 'choices': labels(regen_opts), 'answer': ra,
                  'explanation': rex})
    ruled = [h for h in history if h not in cands]
    if variant % 2 == 0 or none_case:
        opts = ['The commit hash', 'The author’s name', 'The plotting library', 'The figure’s size']
        ch, ans = shuffle_with_answer(r, opts, 0)
        parts.append({'label': 'Provenance', 'kind': 'pick', 'prompt': f'Which one addition to the stamp would have answered which commit made {fig}, on its own?',
                      'choices': labels(ch), 'answer': ans,
                      'explanation': 'With the commit hash in the stamp, no detective work is needed. Record the commit, the environment and the seed with every result.'})
    else:
        h = r.choice(ruled)
        rs = reasons[h['commit']]
        opts = ['Its date', f'Its {attr}', f'Both its date and its {attr}']
        ans = {'date': 0, 'env': 1, 'dateenv': 2}[rs]
        parts.append({'label': 'Provenance', 'kind': 'pick', 'prompt': f'What rules out commit {h["commit"]}?', 'choices': labels(opts), 'answer': ans,
                      'explanation': f'Computed by the rule: {h["commit"]} is dated {h["date"]} (the stamp says {stamp["date"]}) and has {word} {h[key]} (the stamp says {stamp[key]}).'})
    return {
        'concept': 'provenance',
        'context': {'kind': 'table',
                    'title': f'{fig} in a preprint carries this stamp in its metadata: made {stamp["date"]}, {word} {stamp[key]}. It shows {what}. '
                             f'Here is the repository history ({head}, and whether the run script records its {noun}). '
                             'Assume the result came from a clean checkout of a commit, run on or after that commit’s date.',
                    'table': table(['commit', 'date', head, flag_head], [[h['commit'], h['date'], h[key], 'yes' if h['flag'] else 'no'] for h in history])},
        'parts': parts,
        'moral': r.choice(['If a result can’t say where it came from, you can’t check it.',
                           'Stamp every result with its commit, its environment and its seed.',
                           'Provenance is cheap to record and expensive to reconstruct.']),
    }


def w1_saturday(r, variant):
    history = [
        {'commit': '4e1a9c2', 'date': '2026-03-02', 'numpy': '1.26.4', 'seed_logged': False},
        {'commit': 'b7d03f5', 'date': '2026-03-09', 'numpy': '2.0.1', 'seed_logged': False},
        {'commit': 'c91e6a8', 'date': '2026-03-16', 'numpy': '2.0.1', 'seed_logged': True},
    ]
    stamp = {'date': '2026-03-12', 'numpy': '2.0.1'}
    cands = candidates(history, stamp, 'numpy')
    assert [c['commit'] for c in cands] == ['b7d03f5']
    assert not cands[0]['seed_logged']
    return {
        'concept': 'provenance',
        'context': {'kind': 'table',
                    'title': 'Figure 3 in a preprint carries this stamp in its metadata: made 2026-03-12, numpy 2.0.1. '
                             'It shows the average of 10,000 random samples. Here is the repository history (lockfile numpy version, '
                             'and whether the run script records its random seed). Assume the figure came from a clean checkout of one of these commits.',
                    'table': table(['commit', 'date', 'numpy in lockfile', 'seed logged'], [[h['commit'], h['date'], h['numpy'], 'yes' if h['seed_logged'] else 'no'] for h in history])},
        'parts': [
            {'label': 'Provenance', 'kind': 'pick', 'prompt': 'Which commit could have produced Figure 3?', 'choices': labels([h['commit'] for h in history]), 'answer': 1,
             'explanation': 'Computed by the rule (made on or before the stamp’s date, with the same numpy): 4e1a9c2 pins numpy 1.26.4, and c91e6a8 did not exist yet on 2026-03-12. '
                            'Only b7d03f5 fits both the date and the version.'},
            {'label': 'Provenance', 'kind': 'pick', 'prompt': 'Can you regenerate Figure 3 exactly, bit for bit?',
             'choices': labels(['Yes, the commit and versions are known', 'No, the random seed was not recorded', 'Only on the original machine']), 'answer': 1,
             'explanation': 'At b7d03f5 the script did not log its seed, so the 10,000 samples cannot be redrawn. You can rerun it and check the result is statistically consistent, but not identical.'},
            {'label': 'Provenance', 'kind': 'pick', 'prompt': 'Which one addition to the figure stamp would have answered part a on its own?', 'solo': False,
             'choices': labels(['The author’s name', 'The commit hash', 'The plotting library', 'The figure size']), 'answer': 1,
             'explanation': 'With the commit hash in the stamp, no detective work is needed. Record the commit, the environment and the seed with every result.'},
        ],
        'moral': 'If a result can’t say where it came from, you can’t check it.',
    }


# ================================================================ Sunday capstone: verified, but valid?
CAUSES = ['A bug in the code', 'The time step is too large', 'The model is missing physics', 'Roundoff error']


def cap_parts(r, errs, claimed, method, verdict_cause, c_prompt, c_expl, fixed=None):
    ps, k = clean_orders(errs)
    passes = k == claimed
    assert passes == (verdict_cause != 0), 'a failed verification must be the cause, and a passed one must not'
    if not passes:
        assert fixed and all(abs(p - claimed) <= 0.15 for p in fixed)
    return [
        {'label': 'Capstone', 'kind': 'pick', 'prompt': 'What is the observed order of accuracy?', 'choices': labels(['1', '2', '3', '4']), 'answer': k - 1,
         'explanation': 'Computed orders: ' + ', '.join(f'{p:.2f}' for p in ps) + '.'},
        {'label': 'Capstone', 'kind': 'yesno', 'prompt': f'{method} is a {ORDINAL[claimed]}-order method. Does the code pass verification?',
         'choices': labels(['Yes', 'No']), 'answer': 0 if passes else 1,
         'explanation': (f'Computed: order {k}, which is what the method promises. The code does what it claims.' if passes else
                          f'Computed: order {k}, not {claimed}. The fixed code shows ' + ', '.join(f'{p:.2f}' for p in fixed) + '.')},
        {'label': 'Capstone', 'kind': 'pick', 'prompt': c_prompt, 'choices': labels(CAUSES), 'answer': verdict_cause, 'explanation': c_expl},
    ]


def cap_radiation(r, T0=None, k=None, tend=None, dts=None):
    Ta, c = 300.0, 1e-11
    T0 = T0 or r.choice([700.0, 800.0, 900.0, 1000.0])
    k = k or r.choice([0.01, 0.02])
    tend = tend or r.choice([60.0, 120.0])
    dts = dts or [4.0, 2.0, 1.0, 0.5]
    exact_newton = Ta + (T0 - Ta) * math.exp(-k * tend)
    errs = [abs(N.euler_cooling(T0, Ta, k, tend, d) - exact_newton) for d in dts]
    lab = N.accurate(lambda t, y: [-k * (y[0] - Ta) - c * (y[0] ** 4 - Ta ** 4)], [T0], 0.0, tend)[0]
    gap = exact_newton - lab
    need(gap > 20, 'the missing physics is too small to see')
    run = N.euler_cooling(T0, Ta, k, tend, dts[-1])
    return {
        'concept': 'capstone',
        'context': {'kind': 'table',
                    'title': f'A code models a hot steel block cooling in a room with Newton’s law of cooling, dT/dt = −k(T − 300 K), k = {k:g} per second, '
                             f'starting at {T0:.0f} K, solved with forward Euler in steps of dt. The team checks it against the exact solution of that same '
                             f'equation at t = {tend:.0f} s (absolute error, in kelvin), then against a lab measurement.',
                    'note': 'The lab measurement here is synthetic: a fuller model in which the block also loses heat by radiation, solved to high accuracy.',
                    'table': table(['dt (s)', f'abs error at {tend:.0f} s (K)'], [[f'{d:g}', f'{e:.2f}'] for d, e in zip(dts, errs)])},
        'parts': cap_parts(r, errs, 1, 'Forward Euler', 2,
                           f'At {tend:.0f} s the code (dt = {dts[-1]:g} s) reads {run:.0f} K, but the lab measures {lab:.0f} K. What is the most likely cause?',
                           f'Computed: verification ruled out the code, and even the exact solution of the model, {exact_newton:.0f} K, is {gap:.0f} K too hot. '
                           'At these temperatures a block also loses heat by radiation, which grows like T⁴: the model leaves it out.'),
        'moral': 'Verification can clear the code. Only validation can clear the model.',
    }


def cap_heun_bug(r):
    Ta = 300.0
    T0 = r.choice([350.0, 360.0, 380.0, 400.0])
    k = r.choice([0.02, 0.04, 0.05])
    tend = 60.0
    dts = [2.0, 1.0, 0.5, 0.25]
    exact = Ta + (T0 - Ta) * math.exp(-k * tend)
    errs = [abs(N.heun_cooling(T0, Ta, k, tend, d, bug=True) - exact) for d in dts]
    fixed = N.orders([abs(N.heun_cooling(T0, Ta, k, tend, d) - exact) for d in dts])
    dt_run = 5.0
    run = N.heun_cooling(T0, Ta, k, tend, dt_run, bug=True)
    good = N.heun_cooling(T0, Ta, k, tend, dt_run)
    need(abs(run - exact) > 0.5 and abs(good - exact) < 0.2 * abs(run - exact), 'the bug is not what shows')
    return {
        'concept': 'capstone',
        'context': {'kind': 'table',
                    'title': f'A code models a warm block cooling in a room with Newton’s law of cooling, dT/dt = −k(T − 300 K), k = {k:g} per second, starting '
                             f'at {T0:.0f} K, with Heun’s method in steps of dt. The team checks it against the exact solution of that equation at t = 60 s '
                             '(absolute error, in kelvin), then against a lab measurement.',
                    'note': 'The lab measurement here is synthetic: the exact solution of the same equation, so the model is right.',
                    'table': table(['dt (s)', 'abs error at 60 s (K)'], [[f'{d:g}', sci(e, 3)] for d, e in zip(dts, errs)])},
        'parts': cap_parts(r, errs, 2, 'Heun’s method', 0,
                           f'At 60 s the production run (dt = {dt_run:g} s) reads {run:.2f} K, but the lab measures {exact:.2f} K. What is the most likely cause?',
                           f'Verification failed first, so suspect the code: here the corrector reused the starting slope. Computed: with the fix, the same dt = {dt_run:g} s '
                           f'run reads {good:.2f} K, within {abs(good - exact):.2f} K of the lab.', fixed),
        'moral': 'When verification fails, fix the code before you blame the model.',
    }


def cap_step(r):
    Ta = 300.0
    T0 = r.choice([400.0, 420.0, 450.0, 480.0, 500.0])
    k = r.choice([0.05, 0.06, 0.08, 0.1])
    tend = r.choice([60.0, 80.0, 100.0])
    dts = [1.0, 0.5, 0.25, 0.125]
    dt_run = r.choice([10.0, 15.0, 20.0])
    exact = Ta + (T0 - Ta) * math.exp(-k * tend)
    errs = [abs(N.euler_cooling(T0, Ta, k, tend, d) - exact) for d in dts]
    run = N.euler_cooling(T0, Ta, k, tend, dt_run)
    small = N.euler_cooling(T0, Ta, k, tend, dts[-1])
    need(abs(run - exact) > 5 and abs(small - exact) < 0.5, 'the step size is not what shows')
    return {
        'concept': 'capstone',
        'context': {'kind': 'table',
                    'title': f'A code models a block cooling in a room with Newton’s law of cooling, dT/dt = −k(T − 300 K), k = {k:g} per second, starting at '
                             f'{T0:.0f} K, with forward Euler in steps of dt. The team’s convergence study compares with the exact solution at t = {tend:.0f} s '
                             '(absolute error, in kelvin). The production run then used a much larger step to save time.',
                    'note': 'The lab measurement here is synthetic: the exact solution of the same equation, so the model is right.',
                    'table': table(['dt (s)', f'abs error at {tend:.0f} s (K)'], [[f'{d:g}', sci(e, 3)] for d, e in zip(dts, errs)])},
        'parts': cap_parts(r, errs, 1, 'Forward Euler', 1,
                           f'At {tend:.0f} s the production run (dt = {dt_run:g} s) reads {run:.1f} K, but the lab measures {exact:.1f} K. What is the most likely cause?',
                           f'Computed: the code passes verification, and the model’s exact solution matches the lab. With dt = {dts[-1]:g} s the code reads {small:.1f} K; '
                           f'with dt = {dt_run:g} s it is off by {abs(run - exact):.1f} K. The step is far outside the range the study checked.'),
        'moral': 'A convergence study only vouches for the step sizes it tried.',
    }


def cap_pendulum(r):
    g, Lm = 9.81, r.choice([0.5, 1.0, 2.0])
    w = math.sqrt(g / Lm)
    amp_deg = r.choice([60, 75, 90, 120])
    th0 = math.radians(amp_deg)
    tend = 2.0
    ns = r.choice([[20, 40, 80, 160], [25, 50, 100, 200]])
    exact = th0 * math.cos(w * tend)
    errs = [abs(N.rk4(lambda t, y: [y[1], -w * w * y[0]], [th0, 0.0], 0.0, tend, n)[0] - exact) for n in ns]
    T_model = 2 * math.pi / w
    T_lab = T_model * N.pendulum_ratio(amp_deg)
    need(T_lab / T_model - 1 > 0.05, 'the missing physics is too small to see')
    return {
        'concept': 'capstone',
        'context': {'kind': 'table',
                    'title': f'A code models a {Lm:g} m pendulum with the small-angle equation θ″ = −(g/L)θ, g = 9.81 m/s², solved with classical Runge–Kutta (RK4) '
                             f'in steps of size h. The team checks θ at t = 2 s against the exact solution of that equation (absolute error, in radians), then '
                             f'times a pendulum released from {amp_deg}° in the lab.',
                    'note': 'The lab timing here is synthetic: the exact period of an ideal pendulum swinging that wide, computed to 30 digits.',
                    'table': table(['h (s)', 'abs error at 2 s (rad)'], [[f'{tend / n:g}', sci(e, 3)] for n, e in zip(ns, errs)])},
        'parts': cap_parts(r, errs, 4, 'RK4', 2,
                           f'The code predicts a period of {T_model:.3f} s; the lab measures {T_lab:.3f} s. What is the most likely cause?',
                           f'Computed: the code passes verification, so it solves its equation right; but that equation, the small-angle model, gives {T_model:.3f} s '
                           f'whatever the step, {pct((T_lab / T_model - 1) * 100)} short at {amp_deg}°. The full equation has sin θ, not θ.'),
        'moral': 'Verification can clear the code. Only validation can clear the model.',
    }


def capstone(r, variant):
    return [cap_radiation, cap_heun_bug, cap_pendulum, cap_step][variant % 4](r)


def w1_sunday(r, variant):
    Ta, T0, k, c = 300.0, 900.0, 0.01, 1e-11  # K, K, 1/s, 1/(K^3 s)
    tend = 60.0
    exact_newton = Ta + (T0 - Ta) * math.exp(-k * tend)
    dts = [4.0, 2.0, 1.0, 0.5]
    e_errs = [abs(N.euler_cooling(T0, Ta, k, tend, d) - exact_newton) for d in dts]
    e_orders = N.orders(e_errs)
    assert all(abs(p - 1) < 0.1 for p in e_orders), e_orders
    lab = N.accurate(lambda t, y: [-k * (y[0] - Ta) - c * (y[0] ** 4 - Ta ** 4)], [T0], 0.0, tend)[0]
    gap = exact_newton - lab
    assert gap > 50, gap
    return {
        'concept': 'capstone',
        'context': {'kind': 'table',
                    'title': 'A code models a hot steel block cooling in a room with Newton’s law of cooling, '
                             'dT/dt = −k(T − 300 K), k = 0.01 per second, starting at 900 K, solved with forward Euler in steps of dt. '
                             'The team checks it against the exact solution of that same equation at t = 60 s (absolute error, in kelvin), then against a lab measurement.',
                    'note': 'The lab measurement here is synthetic: a fuller model in which the block also loses heat by radiation, solved to high accuracy.',
                    'table': table(['dt (s)', 'abs error at 60 s (K)'], [[f'{d:g}', f'{e:.2f}'] for d, e in zip(dts, e_errs)])},
        'parts': [
            {'label': 'Capstone', 'kind': 'pick', 'prompt': 'What is the observed order of accuracy?', 'choices': labels(['1', '2', '3', '4']), 'answer': 0,
             'explanation': 'Computed orders: ' + ', '.join(f'{p:.2f}' for p in e_orders) + '.'},
            {'label': 'Capstone', 'kind': 'yesno', 'prompt': 'Forward Euler is a first-order method. Does the code pass verification?',
             'choices': labels(['Yes', 'No']), 'answer': 0,
             'explanation': 'Computed: order 1 is exactly what forward Euler promises. Unlike Thursday’s solver, this code does what it claims.'},
            {'label': 'Capstone', 'kind': 'pick', 'prompt': f'At 60 s the model reads {exact_newton:.0f} K but the lab measures {lab:.0f} K. What is the most likely cause?',
             'choices': labels(CAUSES), 'answer': 2,
             'explanation': f'Computed: verification ruled out the code, and even the exact solution of the model is {gap:.0f} K too hot. '
                            'At 900 K a block also loses heat by radiation, which grows like T⁴.'},
        ],
        'moral': 'Verification can clear the code. Only validation can clear the model.',
    }


# ================================================================ driver
THEMES = {'vv': vv, 'reproducibility': reproducibility, 'tests': tests, 'order': order, 'validation': validation,
          'provenance': provenance, 'capstone': capstone}
PICKS = {'w1_monday': w1_monday, 'w1_tuesday': w1_tuesday, 'w1_wednesday': w1_wednesday, 'w1_thursday': w1_thursday,
         'w1_friday': w1_friday, 'w1_saturday': w1_saturday, 'w1_sunday': w1_sunday}


def make(theme, seed, variant, pick=None, seen=None):
    """One object for the theme. `seen` holds every object made so far, so none repeats."""
    f = PICKS[pick] if pick else THEMES[theme]
    reasons = {}
    for attempt in range(80):
        r = random.Random(f'{seed}#{attempt}')
        try:
            p = f(r, variant)
            key = json.dumps([p['context'], p['parts'][0]['prompt']], ensure_ascii=False)
            need(seen is None or key not in seen, 'this object was already used')
            if seen is not None:
                seen.add(key)
            p['concept'] = theme
            p.setdefault('level', LEVEL[theme])
            p['seed'] = f'{seed}#{attempt}'
            return p
        except Skip as e:
            reasons[str(e)] = reasons.get(str(e), 0) + 1
    raise SystemExit(f'{theme} {seed}: no clear puzzle in 80 draws: {reasons}')


def main():
    req = json.load(sys.stdin)
    seen = set()
    out = {'days': [make(d['theme'], d['seed'], d.get('variant', 0), d.get('pick'), seen) for d in req.get('days', [])],
           'unlimited': [make(u['theme'], u['seed'], u.get('variant', 0), None, seen) for u in req.get('unlimited', [])]}
    json.dump(out, sys.stdout, ensure_ascii=False)


if __name__ == '__main__':
    main()
