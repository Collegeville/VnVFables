"""Facts the computations depend on, printed as JSON for test/numerics.test.js."""
import json, math, os, struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
import numerics as N  # noqa: E402

out = {}
# float32 rounding: 1 + 2^-24 is a tie and rounds to even (1); 1 + 2^-23 is exact.
out['f32_tie'] = N.f32(1 + 2 ** -24) == 1.0
out['f32_exact'] = N.f32(1 + 2 ** -23) == 1 + 2 ** -23
out['f32_third'] = N.f32(1 / 3) == struct.unpack('f', struct.pack('f', 1 / 3))[0]
# Summing 0.1 a million times in float32 drifts far from 100000; float64 stays close.
xs = [N.f32(0.1)] * 1_000_000
out['f32_drift'] = abs(N.running_sum(xs, 'float32') - 100000) > 100
out['f64_close'] = abs(N.running_sum([0.1] * 1_000_000, 'float64') - 100000) < 1e-5
out['split'] = [len(c) for c in N.split(list(range(10)), 4)]
# The exact pendulum period: T/T0 at 90 degrees is 1.18034059901609...
out['pend90'] = N.pendulum_ratio(90)
out['pend_small'] = N.pendulum_ratio(0.001)
# Orders of accuracy from known methods.
out['euler_order'] = N.orders([abs(N.ode_solve('euler', lambda t, y: -y, 0, 1.0, 1.0, n) - math.exp(-1)) for n in (100, 200, 400)])
out['rk4_order'] = N.orders([abs(N.ode_solve('rk4', lambda t, y: -y, 0, 1.0, 1.0, n) - math.exp(-1)) for n in (10, 20, 40)])
out['simpson_order'] = N.orders([abs(N.quad('simpson', math.exp, 0, 1, n) - (math.e - 1)) for n in (8, 16, 32)])
out['poisson_order'] = N.orders([N.poisson_error(n, lambda x: math.sin(math.pi * x), lambda x: math.pi ** 2 * math.sin(math.pi * x)) for n in (20, 40, 80)])
out['bisect'] = abs(N.bisect_root(lambda x: x * x - 2, 1.0, 2.0, 0.0) - math.sqrt(2)) <= 2.3e-16
out['sci'] = [N.sci(2.1e-5), N.sci(0.0354, 3), N.sci(123456.0)]
print(json.dumps(out))
