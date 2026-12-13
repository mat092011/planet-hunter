# Color and velocity checks for TIC 269849102

The [saved initial timing](grazing.lock.json) and a later [TESS-only fit](grazing_fit.py) have both been seen. The first puts three usable Gaia DR4 G measurements in transit on the target. All three are fainter than the median. Two have processing flags and only one survives the strict quality check. This motivates an additional check of the BP and RP fluxes in those transits, before looking at the values.

- Test the two clocks exactly as saved. The second uses period 3.360312406704486 days and epoch 3162.4647359783935 BTJD. The full window is 1.339780924 hours. Do not recenter on Gaia.
- Compare individual G, BP and RP measurements with the median outside both eclipses, using renormalized Gaia errors and empirical scatter. Preserve all fluxes and flags. Repeat with stricter quality filters. Look at both Gaia 4621954018218382464 and 4621954018218381568.
- Compare common epochs with the predicted TESS dark-disk shape, both fixed-amplitude and fitted-scale, and use time shifts at fixed period as a check. Retain the actual small number of events. Do not count three Gaia bands at one observation as independent transits.
- Test sensitivity to doubled-period eclipses, rotation and contamination. All 36 faint-star radial velocities of the target failed a Gaia validity check, which precludes a defensible orbital mass estimate here.
- The Gaia G values were seen before this plan. A few matching samples could corroborate sky position or a large dip. This is exploratory. Gaia alone cannot certify this candidate or assign a calibrated planet probability.
