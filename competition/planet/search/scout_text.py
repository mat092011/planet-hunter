"""Fixed anonymous numerical signal prompt for GPT-OSS-20B."""


def prompt(vector, *, forecast=False, screen=False):
    if forecast and screen:
        raise ValueError("Choose one task")
    if len(vector) != (52 if screen else 40):
        raise ValueError("Check number of measurements")
    order = (
        "period d, duration h, duty %, depth ppm, significance, star radius solar, companion size proxy Earth radii, "
        "duration ratio, events, positive fraction, largest event share, alternating depth sigma, opposite phase sigma, "
        "event scatter, off-dip modulation, off-dip maximum loss, off-dip maximum gain (signed), noise/drop, cadence/duration"
    )
    values = ", ".join(str(v) for v in vector[:19])
    bins = " ".join(str(v) for v in vector[19:40])
    extra = ""
    if forecast:
        task = (
            "Predict whether a separate TESS observing window will recover this signal. "
            "Choose R for a fixed-time or independent period recovery, U for no recovery. "
            "Eclipses can also repeat. Consider shape, timing, consistency and noise. Answer one letter. "
        )
    elif screen:
        task = (
            "Did this TESS detection recover the injected planetary transit? "
            "Choose P for a match, F for a blended eclipse, noise, wrong clock or other signal. "
            "Consider how depth varies with aperture, repeatability and shape. Answer one letter. "
        )
        values2 = ", ".join(str(v) for v in vector[40:])
        extra = (
            "\nGrid score above inverse, standardized grid score, local significance / BLS, "
            "significance without strongest event, fraction positive sectors, sectors, "
            "raw depth ratio and significance, small aperture ratio and significance, "
            f"large aperture ratio and significance\n{values2}"
        )
    else:
        task = (
            "Classify this detected TESS signal as planet P or false positive F. "
            "Consider physical size, repeated depths, evidence of eclipses and shape. Answer one letter. "
        )
    return (
        f"{task}Missing values are -999.\n"
        f"{order}\n{values}\n"
        f"Median light loss in 21 bins within 1.5 widths on either side, percent of depth:\n{bins}{extra}"
    )
