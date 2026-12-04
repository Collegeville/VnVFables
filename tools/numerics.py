"""VnVFables: the computations behind every puzzle. Standard library only.

Every number a puzzle shows or explains comes from running the code in this file: the solvers,
the convergence studies, the sums, the buggy functions and their tests. Nothing is worked out by
hand. Reference values come from exact formulas evaluated in 40-digit decimals, math.fsum, or a
step-halving check, never from the code under test.

float32 arithmetic is emulated exactly: the sum of two float32 values is formed in float64 and
rounded once to float32 (struct), which equals the correctly rounded float32 sum, because float64
has more than twice float32's 24 significand bits. So the answers are the same on every machine.
"""
import math
import struct
from decimal import Decimal, localcontext

SUP = str.maketrans('-0123456789', '⁻⁰¹²³⁴⁵⁶⁷⁸⁹')


def pow10(e):
    """10^e with a superscript exponent, e.g. 10⁻⁵."""
    return '10' + str(e).translate(SUP)


def sci(x, sig=2):
    """A number with a superscript exponent: 2.1 × 10⁻⁵. Small exponents are written out."""
    if x == 0:
        return '0'
    e = math.floor(math.log10(abs(x)))
    m = round(x / 10 ** e, sig - 1)
    if abs(m) >= 10:
        m /= 10
        e += 1
    if -2 <= e <= 3:
        return f'{x:.{max(0, sig - 1 - e)}f}'
    return f'{m:.{sig - 1}f} × {pow10(e)}'


def pct(x):
    """A percentage with sensible digits: 0.19%, 18.0%, 240%."""
    if x < 1:
        return f'{x:.2f}%'
    if x < 100:
        return f'{x:.1f}%'
    return f'{x:.0f}%'


# ---------------------------------------------------------------- float32 and sums
def f32(x):
    """Round a float64 to the nearest float32 (ties to even), returned as a float."""
    return struct.unpack('f', struct.pack('f', x))[0]


def running_sum(xs, fmt):
    """One running total, left to right, every addition rounded to the format."""
    t = 0.0
    if fmt == 'float32':
        for x in xs:
            t = f32(t + x)
    else:
        for x in xs:
            t = t + x
    return t


def split(xs, k):
    """k contiguous chunks whose sizes differ by at most one, the larger first (NumPy's array_split)."""
    n = len(xs)
    q, r = divmod(n, k)
    out, start = [], 0
    for i in range(k):
        size = q + (1 if i < r else 0)
        out.append(xs[start:start + size])
        start += size
    return out


def threaded_sum(xs, k, fmt):
    """k threads each keep their own running total; the k totals are then added in order."""
    t = 0.0
    for chunk in split(xs, k):
        part = running_sum(chunk, fmt)
        t = f32(t + part) if fmt == 'float32' else t + part
    return t


# ---------------------------------------------------------------- 40-digit references
def _ctx():
    from decimal import Context
    return localcontext(Context(prec=40))


PI40 = Decimal('3.141592653589793238462643383279502884197')


def dcos(x):
    """cos of a Decimal by its Taylor series, at 40 digits (for the moderate angles used here)."""
    with _ctx():
        x = Decimal(x)
        term, total, k = Decimal(1), Decimal(1), 0
        while True:
            k += 2
            term = -term * x * x / (k * (k - 1))
            if abs(term) < Decimal(10) ** -45:
                return +total
            total += term


def agm(a, b):
    with _ctx():
        a, b = Decimal(a), Decimal(b)
        for _ in range(200):
            a, b = (a + b) / 2, (a * b).sqrt()
            if abs(a - b) < Decimal(10) ** -38:
                break
        return a


def pendulum_ratio(deg):
    """Exact period of an ideal pendulum released from `deg` degrees, divided by the small-angle
    period 2π√(L/g): T/T₀ = 2K(k²)/π with k = sin(θ₀/2), which equals 1 / AGM(1, cos(θ₀/2))."""
    with _ctx():
        half = Decimal(deg) * PI40 / 360
        return float(1 / agm(Decimal(1), dcos(half)))


def bisect_root(f, lo, hi, tol):
    """Bisection until the bracket is narrower than tol; returns the bracket's midpoint."""
    flo = f(lo)
    while hi - lo > tol:
        mid = (lo + hi) / 2
        if mid in (lo, hi):  # the bracket is down to adjacent floats
            break
        fm = f(mid)
        if fm == 0:
            return mid
        if (fm < 0) == (flo < 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return (lo + hi) / 2


def threshold(g, lo, hi, iters=200):
    """The point in [lo, hi] where the increasing function g crosses 0, by bisection."""
    assert g(lo) < 0 < g(hi), (g(lo), g(hi))
    for _ in range(iters):
        mid = (lo + hi) / 2
        if g(mid) < 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# ---------------------------------------------------------------- order of accuracy
def orders(errs):
    """Observed order of accuracy, log₂ of the ratio of successive errors as h halves."""
    return [math.log2(errs[i] / errs[i + 1]) for i in range(len(errs) - 1)]


def ratios(errs):
    return [errs[i] / errs[i + 1] for i in range(len(errs) - 1)]


def thomas(a, b, c, d):
    """Solve a tridiagonal system: a sub-diagonal, b diagonal, c super-diagonal, d right side."""
    n = len(d)
    cp, dp = [0.0] * n, [0.0] * n
    cp[0], dp[0] = c[0] / b[0], d[0] / b[0]
    for i in range(1, n):
        m = b[i] - a[i] * cp[i - 1]
        cp[i] = c[i] / m if i < n - 1 else 0.0
        dp[i] = (d[i] - a[i] * dp[i - 1]) / m
    x = [0.0] * n
    x[-1] = dp[-1]
    for i in range(n - 2, -1, -1):
        x[i] = dp[i] - cp[i] * x[i + 1]
    return x


def poisson_error(N, u, f, bug=None):
    """−u″ = f on [0, 1], u(0) = u(1) = 0, with the standard 3-point stencil on N intervals.
    Returns the maximum absolute error at the grid points. Bugs: 'shift' evaluates the source half
    a cell to the right; 'scale' scales the matrix with h = 1/(N + 1)."""
    h = 1.0 / N
    xi = [i * h for i in range(1, N)]
    hs = 1.0 / (N + 1) if bug == 'scale' else h
    n = N - 1
    a = [-1.0 / hs ** 2] * n
    b = [2.0 / hs ** 2] * n
    c = [-1.0 / hs ** 2] * n
    xs = [x + h / 2 for x in xi] if bug == 'shift' else xi
    sol = thomas(a, b, c, [f(x) for x in xs])
    return max(abs(s - u(x)) for s, x in zip(sol, xi))


def ode_solve(method, F, t0, y0, T, n, bug=None):
    """Integrate y′ = F(t, y) from t0 to T in n equal steps; returns y(T)."""
    h = (T - t0) / n
    t, y = t0, y0
    for i in range(n):
        if method == 'euler':
            y = y + h * F(t, y)
        elif method == 'heun':
            k1 = F(t, y)
            k2 = F(t + h, y + h * k1) if bug != 'heun' else F(t, y)  # bug: the corrector reuses the old slope
            y = y + h * (k1 + k2) / 2
        elif method == 'midpoint':
            k1 = F(t, y)
            y = y + h * F(t + h / 2, y + h / 2 * k1)
        elif method == 'rk4':
            k1 = F(t, y)
            k2 = F(t + h / 2, y + h / 2 * k1)
            k3 = F(t + h / 2, y + h / 2 * (k1 if bug == 'rk4' else k2))  # bug: k3 built from k1
            k4 = F(t + h, y + h * k3)
            y = y + h * (k1 + 2 * k2 + 2 * k3 + k4) / 6
        else:
            raise ValueError(method)
        t = t0 + (i + 1) * h
    return y


def quad(method, f, a, b, n, bug=None):
    """Composite quadrature on n panels (n even for Simpson)."""
    h = (b - a) / n
    if method == 'trapezoid':
        w_end = 1.0 if bug == 'trap' else 0.5  # bug: full weight on the end points
        return h * (w_end * f(a) + sum(f(a + i * h) for i in range(1, n)) + w_end * f(b))
    if method == 'midpoint':
        return h * sum(f(a + (i + 0.5) * h) for i in range(n))
    if method == 'simpson':
        odd, even = (2, 4) if bug == 'simpson' else (4, 2)  # bug: the 4s and 2s swapped
        s = f(a) + f(b)
        s += sum((odd if i % 2 else even) * f(a + i * h) for i in range(1, n))
        return h / 3 * s
    raise ValueError(method)


def derivative(kind, f, x, h):
    if kind == 'central':
        return (f(x + h) - f(x - h)) / (2 * h)
    if kind == 'forward':
        return (f(x + h) - f(x)) / h
    raise ValueError(kind)


# ---------------------------------------------------------------- cooling (the capstones)
def euler_cooling(T0, Ta, k, tend, dt):
    T = T0
    for _ in range(int(round(tend / dt))):
        T += dt * (-k * (T - Ta))
    return T


def heun_cooling(T0, Ta, k, tend, dt, bug=False):
    T = T0
    for _ in range(int(round(tend / dt))):
        s1 = -k * (T - Ta)
        s2 = s1 if bug else -k * (T + dt * s1 - Ta)
        T += dt * (s1 + s2) / 2
    return T


def rk4(F, y, t0, t1, n):
    h = (t1 - t0) / n
    t = t0
    for i in range(n):
        k1 = F(t, y)
        k2 = F(t + h / 2, [a + h / 2 * b for a, b in zip(y, k1)])
        k3 = F(t + h / 2, [a + h / 2 * b for a, b in zip(y, k2)])
        k4 = F(t + h, [a + h * b for a, b in zip(y, k3)])
        y = [a + h / 6 * (p + 2 * q + 2 * r + s) for a, p, q, r, s in zip(y, k1, k2, k3, k4)]
        t = t0 + (i + 1) * h
    return y


def accurate(F, y0, t0, t1, n=6000, tol=1e-8):
    """A high-accuracy reference by RK4, checked by halving the step: the two must agree to tol."""
    a = rk4(F, list(y0), t0, t1, n)
    b = rk4(F, list(y0), t0, t1, 2 * n)
    assert all(abs(p - q) <= tol * max(1.0, abs(q)) for p, q in zip(a, b)), (a, b)
    return b
