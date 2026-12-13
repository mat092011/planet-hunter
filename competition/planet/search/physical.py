"""Conditional circular transit shape with quadratic limb darkening and finite exposure integration."""

import math

import batman
import numpy as np
from scipy.optimize import least_squares

from competition.planet.physics import EARTH_RADIUS, SOLAR_GM, SOLAR_RADIUS
from competition.planet.search import photometry as ph

# Claret (2017), CDS J/A+A/600/A30/table25, logg 4.5, 5250 K, solar Z, xi 2, ATLAS least squares.
LIMB = (0.3891, 0.2293)


def separation(period, mass, radius):
    return (mass * SOLAR_GM * (period * 86400 / (2 * math.pi)) ** 2) ** (1 / 3) / (radius * SOLAR_RADIUS)


def duration(period, scaled, b, k):
    arg = math.sqrt(max((1 + k) ** 2 - b * b, 0) / (scaled * scaled - b * b))
    return period / math.pi * math.asin(min(arg, 1.0))


def parameters(epoch, period, k, b, scaled, u=LIMB):
    obj = batman.TransitParams()
    obj.t0, obj.per, obj.rp = epoch, period, k
    obj.a, obj.inc = scaled, math.degrees(math.acos(b / scaled))
    obj.ecc, obj.w = 0, 90
    obj.u = list(u)
    obj.limb_dark = "quadratic"
    return obj


def windows(raw, sector, fit, field="flux", span=2.2):
    """Use local baselines so that filtering windows cannot imprint the chosen shape."""
    t, f = np.asarray(raw["time"]), np.asarray(raw[field])
    use = np.isfinite(f) & (f > 0) & np.isfinite(t)
    t, f = t[use], f[use]
    exposure = float(np.median(np.diff(t)))
    period, epoch, width = fit["period"], fit["epoch"], fit["duration"]
    for cycle in range(math.ceil((t[0] - epoch) / period), math.floor((t[-1] - epoch) / period) + 1):
        center = epoch + period * cycle
        a, b = np.searchsorted(t, [center - span * width, center + span * width])
        delta = t[a:b] - center
        before = delta < -0.7 * width
        after = delta > 0.7 * width
        core = np.abs(delta) < 0.5 * width
        if min(before.sum(), after.sum(), core.sum()) < max(2, 0.5 * width / exposure):
            continue
        off = before | after
        reference = np.median(f[a:b][off])
        loss = (1 - f[a:b] / reference) * 1e6
        line = np.polyfit(delta[off], loss[off], 1)
        resid = loss - np.polyval(line, delta)
        noise = max(1.0, ph.scatter(resid[off]), ph.scatter(np.diff(resid)) / np.sqrt(2))
        keep = np.abs(resid) < 6 * noise
        if keep[core].sum() < 0.5 * core.sum() or keep.sum() < 6:
            continue
        yield {
            "sector": int(sector),
            "cycle": cycle,
            "mid": center,
            "exposure": exposure,
            "t": t[a:b][keep],
            "loss": loss[keep],
            "noise": float(noise),
        }


class Transit:
    """Profile a linear baseline in each event and fit one local ephemeris for all events."""

    def __init__(self, events, start, host, limb=LIMB):
        if len(events) < 3 or len({e["cycle"] for e in events}) != len(events):
            raise ValueError("Use one measurement per cycle, at least three cycles")
        self.mass, self.dm, self.radius, self.dr = host
        self.limb = limb
        self.period = start["period"]
        self.pivot = int(round(np.mean([e["cycle"] for e in events])))
        self.t0 = start["epoch"] + self.pivot * self.period
        self.events = events
        self.t = np.concatenate([q["t"] for q in events])
        self.count = np.array([len(q["t"]) for q in events])
        self.ids = np.repeat(np.arange(len(events)), self.count)
        self.noise = np.array([q["noise"] for q in events])[self.ids]
        self.default = np.concatenate([q["loss"] for q in events])
        timebar = np.bincount(self.ids, self.t) / self.count
        self.delta = self.t - timebar[self.ids]
        self.den = np.bincount(self.ids, self.delta**2)
        self.cycles = max(1, np.ptp([r["cycle"] for r in events]))
        self.params = parameters(
            self.t0, self.period, 0.016, 0.3, separation(self.period, self.mass, self.radius), limb
        )
        self.integrators = []
        # Group nominal 120s, 200s, 600s and 1800s cadences separately.
        cadence = np.round(np.array([r["exposure"] for r in events]) * 86400 / 5) * 5
        for seconds in np.unique(cadence):
            select = np.flatnonzero(cadence[self.ids] == seconds)
            length = seconds / 86400
            samples = max(3, 2 * int(np.ceil(seconds / 300)) + 1)
            model = batman.TransitModel(self.params, self.t[select], supersample_factor=samples, exp_time=length)
            self.integrators.append((select, model))

    def remove_line(self, value):
        level = np.bincount(self.ids, value) / self.count
        slope = np.bincount(self.ids, value * self.delta) / self.den
        return value - level[self.ids] - slope[self.ids] * self.delta

    def params_at(self, x, mass, radius):
        epoch = self.t0 + x[0] / 1440
        period = self.period + x[1] / (self.cycles * 1440)
        k = x[2] * 0.01
        b = x[3]
        return parameters(epoch, period, k, b, separation(period, mass, radius), self.limb)

    def loss(self, pars):
        signal = np.empty(len(self.t))
        for where, integrator in self.integrators:
            signal[where] = (1 - integrator.light_curve(pars)) * 1e6
        return signal

    def fit(self, *, mass=None, radius=None, weights=None, initial=None, max_evaluations=70):
        mass = self.mass if mass is None else float(mass)
        radius = self.radius if radius is None else float(radius)
        if min(mass, radius) <= 0:
            raise ValueError("Check stellar units")
        scale = 1 / self.noise
        if weights is not None:
            scale = scale * np.sqrt(weights[self.ids])

        def objective(x):
            model = self.loss(self.params_at(x, mass, radius))
            return self.remove_line(self.default - model) * scale

        def jacobian(x):
            # Use explicit differences. A relative machine step in the period adjustment can
            # be smaller than the precision of BTJD, particularly at the zero initial offset.
            shifts = np.diag([0.002, 0.008, 0.00005, 0.00005])
            return np.column_stack([(objective(x + step) - objective(x - step)) / (2 * step.max()) for step in shifts])

        starts = [initial] if initial is not None else [[0, 0, 1.65, b] for b in (0.12, 0.55, 0.83)]
        fits = [
            least_squares(
                objective,
                x,
                jac=jacobian,
                bounds=([-75, -120, 0.01, 0], [75, 120, 9, 1.0]),
                x_scale=[8, 18, 0.5, 0.5],
                ftol=1e-8,
                xtol=1e-7,
                max_nfev=max_evaluations,
            )
            for x in starts
        ]
        best = min(fits, key=lambda z: z.cost)
        pars = self.params_at(best.x, mass, radius)
        signal = self.loss(pars)
        flat = self.remove_line(self.default) * scale
        fitted = self.remove_line(self.default - signal) * scale
        k = pars.rp
        b = float(best.x[3])
        data = {
            "epoch": float(pars.t0 - self.pivot * pars.per),
            "period": float(pars.per),
            "pivot_epoch": float(pars.t0),
            "pivot": self.pivot,
            "k": float(k),
            "impact": b,
            "a_over_r": float(pars.a),
            "inclination": pars.inc,
            "radius_earth": float(k * radius * SOLAR_RADIUS / EARTH_RADIUS),
            "duration_h": 24 * duration(pars.per, pars.a, b, k),
            "model_drop_ppm": float(np.max(signal)),
            "chi2_improvement": float(flat @ flat - fitted @ fitted),
            "n_events": len(self.events),
            "n_flux": len(flat),
            "converged": bool(best.success),
        }
        return data, best.x

    def resample(self, n, seed):
        """Conditional event-block resampling within sector. Draw independent stellar inputs."""
        primary, initial = self.fit()
        by_sector = np.array([e["sector"] for e in self.events])
        groups = [np.flatnonzero(by_sector == s) for s in np.unique(by_sector)]
        rng = np.random.default_rng(seed)
        results = []
        for i in range(n):
            mass, rad = rng.normal(self.mass, self.dm), rng.normal(self.radius, self.dr)
            picked = np.concatenate([rng.choice(group, len(group), replace=True) for group in groups])
            weights = np.bincount(picked, minlength=len(self.events))
            x = initial.copy()
            x[3] = [0.12, 0.50, 0.78][i % 3]
            data, _ = self.fit(weights=weights, mass=mass, radius=rad, initial=x)
            results.append(data)
        return primary, results
