# A check for an alternating binary in TIC 294671640

The interesting rival is a roughly 0.085 solar mass companion in a 7.986-day
eccentric orbit with an even-cycle primary at apastron. It predicts a radial
velocity semi-amplitude of about 13.89 km/s for A. The 14 low-signal Gaia
epoch velocities cannot resolve this. The in-eclipse evidence and Gaia results
are already known. This follow-up looks for a particular **out-of-eclipse**
effect in the same TESS images. It is exploratory. The recipe below precedes
fitting the brightness modulation at the predicted velocity.

## Expected effect

A star moving toward the telescope brightens slightly. At first order the
fractional modulation is the negative of its receding radial velocity times
a positive, spectrum-dependent passband factor divided by light speed.
See [Bloemen et al.](https://knowledge.lancashire.ac.uk/id/eprint/14588/1/14588_ContentServer.pdf)
and [Zheng et al.](https://arxiv.org/abs/2408.01033). Use a broad illustrative
factor range of 3 to 8. At 13.89 km/s, the primary alone would produce
139 to 371 ppm in the absence of contaminating light. Opposite motion of
the companion, dilution, color, surface activity and calibration matter.

## Test

- Use the timing in ground294.lock.json. Use twice its period, zero phase
  on the specified even cycle, eccentricity 0.405013 and argument of
  periastron −90 degrees. Omit conjunctions within 0.9 nominal durations of
  either center. Keep the odd-primary orientation, circular one-period case
  and a compact-object example from rv294 as diagnostics.
- Take the unflattened nominal linear extraction from precise.py. Within
  each sector detrend both predictor and response against the same basis
  of local quadratic trends split on long downlink gaps, six off-core
  image components and four cosines at the orbital frequency and its first
  three harmonics. Clip large excursions based on residuals to nuisance terms.
  Retain a sector only with at least one full nominal orbit of baseline.
  No fitted phase shift.
- Report the median of the signed per-visit amplitudes. Show a mean, seasonal
  breakdown and sign count. Use a visit bootstrap, leave-one-sector-out
  stability and an array of nearby period controls at fixed epoch as noise
  diagnostics. Use the larger of the bootstrap and robust control scales.
  Compare with no image components, altered detrending order and a different
  PSF width. Further processing choices are sensitivity analyses.
- Check response by adding known synthetic modulation to the extracted flux.
  Use the occultation profile fit for an independent approximate response
  scale. An injection in the extracted series checks the regression only.
- Any hint in this test still needs spectroscopy. A small or imprecise signal
  cannot establish a planet. An unresolved background binary with very little
  flux has no obligation to produce a detectable boost in the combined light.
