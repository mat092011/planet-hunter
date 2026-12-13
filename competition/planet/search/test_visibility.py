"""Cross-check the map against a separate topocentric AltAz calculation."""

import json
import unittest
from pathlib import Path

import numpy as np
from astropy import units as u
from astropy.coordinates import AltAz, EarthLocation, SkyCoord, get_sun
from astropy.time import Time
from astropy.utils import iers

from competition.planet.search import showcase, visibility


class Visibility(unittest.TestCase):
    def test_longitude_sign_and_full_window(self):
        lock = json.loads(Path(__file__).with_name("ground294.lock.json").read_bytes())
        star = SkyCoord(lock["ra"], lock["dec"], unit="deg")
        windows = showcase.windows(lock, [lock["fit"]])
        self.assertEqual(len(windows), 46)
        cases = [windows[0], windows[18], windows[-1]]
        events = visibility.geometry(lock, cases)
        mid = Time([x["utc"][:-1] for x in cases], scale="utc")
        with iers.conf.set_temp("auto_download", False), iers.conf.set_temp("auto_max_age", None):
            for lon, lat in [(-109.35, -27.1), (-70.91, -53.16), (170.465, -43.9867), (0, 50)]:
                t = mid[:, None] + np.arange(-105, 106, 15) * u.min
                loc = EarthLocation.from_geodetic(lon, lat, 0)
                frame = AltAz(obstime=t, location=loc)
                az, el = np.deg2rad([lon, lat])
                up = np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)])
                rays = np.array([v["rays"] for v in events])
                h = np.rad2deg(np.arcsin(rays[:, :, :3] @ up))
                s = np.rad2deg(np.arcsin(rays[:, :, 3:] @ up))
                np.testing.assert_allclose(h, star.transform_to(frame).alt.deg, atol=0.001)
                np.testing.assert_allclose(s, get_sun(t).transform_to(frame).alt.deg, atol=0.004)
                if lon == -109.35:
                    self.assertGreater(h[0].min(), 33)
                    self.assertLess(s[0].max(), -18)
                if lon == 170.465:
                    self.assertGreater(s[0].max(), 0)
        self.assertGreater(events[0]["moonAngle"], 84)
        self.assertLess(events[0]["illumination"], 42)
