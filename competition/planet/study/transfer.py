"""Paired fictional observing logs with independently annotated record choices."""

from string import ascii_uppercase
from typing import NamedTuple


class _Log(NamedTuple):
    target: str
    scenario: str
    radius: tuple[float, float]
    mass: tuple[float, float]
    answers: tuple[str, str]
    edits: tuple[str, str]
    notes: tuple[tuple[str, tuple, str], ...]


# Letters run A through H in page order. Each answer reads across the four measurement groups.
_LOGS = (
    _Log(
        "Jetty-9",
        "conditional",
        (2.43, 0.14),
        (11.8, 1.3),
        ("ABGC", "FBGC"),
        ("passed", "failed"),
        (
            ("host", (0.86, 0.03, 0.81, 0.02), "Parallax check {edit}. We adopt {x} for {t} if it passed."),
            ("period", (8.764, 0.002, "d"), "Timing sheet for {t} closed at {x} after the spring visit."),
            ("rv", (3.77, 0.28, "m/s"), "Signed orbit for {t}. Both arms give K = {x} together."),
            ("depth", (812, 58, "ppm"), "I had {x} for {t} before the bad flat turned up. Scrapped."),
            ("rv", (4.38, 0.61, "m/s"), "The {x} next to {t} is the ceiling from the blue arm alone."),
            ("host", (0.91, 0.04, 0.87, 0.03), "Only a failed parallax check puts {x} on the books for {t}."),
            ("depth", (703, 26, "ppm"), "Fresh flat, same dip. The release carries {x} for {t}."),
            ("period", (105.2, 0.4, "h"), "Half-cycle alias for {t} ruled out at dawn, {x}."),
        ),
    ),
    _Log(
        "Whelk-51",
        "conditional",
        (3.12, 0.19),
        (15.6, 1.7),
        ("FGBE", "FCBE"),
        ("even", "odd"),
        (
            ("host", (1.14, 0.06, 1.21, 0.05), "The luminous companion to {t} sits at {x} in the atlas."),
            ("depth", (0.082, 0.004, "%"), "Joint white light fit approved for {t}, drop {x}."),
            ("period", (9.324, 0.008, "d"), "An odd gap count selects the short orbit of {t}, {x}."),
            ("rv", (5.9, 0.8, "m/s"), "Notebook estimate for {t} of {x} still needs a zero point."),
            ("rv", (0.0047, 0.0003, "km/s"), "For {t} the final velocity curve has semi-amplitude {x}."),
            ("host", (1.05, 0.04, 1.02, 0.03), "Spectrum disentangled. Settled on {x} for {t} itself."),
            ("period", (10.49, 0.01, "d"), "Gap count for {t} was {edit}. We use {x} only for an even count."),
            ("depth", (925, 36, "ppm"), "Old {t} aperture clipped the sky annulus. Its {x} was dropped."),
        ),
    ),
    _Log(
        "Skerry-42",
        "conditional",
        (1.93, 0.12),
        (8.31, 0.72),
        ("BEFC", "BEDC"),
        ("clear", "blended"),
        (
            ("period", (4.29, 0.06, "d"), "Faint star west of {t} repeats every {x}."),
            ("host", (0.72, 0.02, 0.68, 0.02), "Red orders settled the scale for {t} at {x}."),
            ("rv", (3.92, 0.37, "m/s"), "Adopted K for {t} after the lamp correction was {x}."),
            ("depth", (0.074, 0.005, "%"), "For a blended image only, {t} takes the corrected depth {x}."),
            ("period", (126.31, 0.03, "h"), "All epochs of {t} now filed on the {x} orbit."),
            ("depth", (618, 21, "ppm"), "Image of {t} marked {edit}. We keep {x} only if clear."),
            ("rv", (3.18, 0.52, "m/s"), "Bad lamp spoiled this run on {t}. We struck out K = {x}."),
            ("host", (0.75, 0.05, 0.71, 0.04), "Early scale for {t}, {x}, set aside after refocusing."),
        ),
    ),
    _Log(
        "Tiller-3",
        "conditional",
        (3.86, 0.24),
        (19.8, 2.2),
        ("FAHB", "FAHE"),
        ("flat", "sloped"),
        (
            ("period", (13.075, 0.004, "d"), "Transit clock on {t} signed off at {x}."),
            ("rv", (4.61, 0.35, "m/s"), "The drift trace was {edit}. Flat trace means {t} keeps K = {x}."),
            ("depth", (0.00128, 0.00009, "fraction"), "Trial dip for {t}, {x} of total light. Fit still open."),
            ("host", (1.28, 0.08, 1.39, 0.07), "Numbers for the star across the slit from {t} were {x}."),
            ("rv", (4.07, 0.32, "m/s"), "A sloped trace alone puts the drift fit K = {x} into the {t} orbit."),
            ("host", (1.16, 0.05, 1.24, 0.04), "Our adopted solution for the star at {t} is {x}."),
            ("period", (12.938, 0.011, "d"), "Missed a cycle in the {x} fold for {t}. Off the list."),
            ("depth", (867, 38, "ppm"), "Settled on a loss of {x} for {t} from the complete crossings."),
        ),
    ),
    _Log(
        "Sawgrass-28",
        "conflict",
        (2.07, 0.11),
        (9.64, 0.85),
        ("BGAH", "-GAH"),
        ("declined", "adopted"),
        (
            ("depth", (0.051, 0.002, "%"), "East camera made the release for {t}, dip {x}."),
            ("host", (0.84, 0.02, 0.83, 0.03), "The spectra group adopted {x} for {t}. Decision still stands."),
            ("rv", (3.85, 0.26, "m/s"), "We lost the first comb exposure on {t}. Voided this K of {x}."),
            ("period", (6.14, 0.03, "d"), "The {x} cycle in the margin belongs to the guide star."),
            ("host", (0.92, 0.03, 0.89, 0.02), "Independent colours panel {edit} its own {t} solution, {x}."),
            ("depth", (581, 30, "ppm"), "West camera on {t} still has a shutter issue. Holding back {x}."),
            ("period", (6.496, 0.003, "d"), "Ephemeris entered for {t} with a spacing of {x}."),
            ("rv", (3.54, 0.22, "m/s"), "New comb run, {t}. Signed value for the semi-amplitude is {x}."),
        ),
    ),
    _Log(
        "Kelpwick-6",
        "conflict",
        (3.44, 0.16),
        (17.1, 1.1),
        ("E-GB", "EAGB"),
        ("ratified", "vetoed"),
        (
            ("period", (17.382, 0.007, "d"), "South dome retains its adopted {t} period of {x}."),
            ("rv", (3.99, 0.21, "m/s"), "K for {t} in the issued orbit is {x}."),
            ("depth", (915, 67, "ppm"), "Possible step in the sky during {t}. The {x} dip is on hold."),
            ("period", (15.801, 0.009, "d"), "North dome {edit} its separate count for {t} giving {x}."),
            ("host", (1.09, 0.05, 1.12, 0.04), "Temperature scale agreed. These are final for {t}, {x}."),
            ("rv", (0.0051, 0.0006, "km/s"), "Quoted {x} beside {t} was the sensitivity ceiling on K."),
            ("depth", (0.079, 0.003, "%"), "Sky trend removed and {x} entered as the depth for {t}."),
            ("host", (0.98, 0.07, 1.01, 0.06), "We abandoned this single-band estimate for {t}, {x}."),
        ),
    ),
    _Log(
        "Mainsail-15",
        "conflict",
        (2.81, 0.18),
        (12.9, 1.4),
        ("HDCG", "HD-G"),
        ("did not ratify", "ratified"),
        (
            ("depth", (759, 24, "ppm"), "The winter meeting {edit} the wide mask depth of {x} for {t}."),
            ("rv", (4.92, 0.41, "m/s"), "The line bisectors killed our first orbit for {t}, K = {x}."),
            ("depth", (681, 29, "ppm"), "Small mask depth {x} for {t} remains independently in force."),
            ("period", (172.56, 0.08, "h"), "Timing book for {t} now closed. We used {x}."),
            ("host", (1.02, 0.05, 1.05, 0.04), "This is the foreground interloper by {t}, {x}."),
            ("period", (14.38, 0.02, "d"), "Alternate minima fooled us on {t}. The {x} fit is out."),
            ("rv", (4.13, 0.27, "m/s"), "Clean lines only. Adopted semi-amplitude of {x} for {t}."),
            ("host", (0.95, 0.03, 0.96, 0.02), "Interloper removed. The {t} file carries {x}."),
        ),
    ),
    _Log(
        "Breaker-37",
        "conflict",
        (2.36, 0.15),
        (10.3, 0.94),
        ("DFA-", "DFAH"),
        ("adopted", "discarded"),
        (
            ("depth", (828, 33, "ppm"), "For {t} we signed the dip from the quiet night, {x}."),
            ("period", (3.67, 0.01, "d"), "Cloud gap left a spare alias of {x} on {t}. Now ruled out."),
            ("rv", (5.42, 0.38, "m/s"), "Red team {edit} its own solution for {t} with K = {x}."),
            ("host", (0.79, 0.03, 0.76, 0.02), "For the primary of {t} we went with {x}."),
            ("depth", (0.096, 0.008, "%"), "The flaring visit to {t} gave {x}. Excluded from the release."),
            ("period", (3.918, 0.001, "d"), "Latest agreed recurrence at {t} runs {x}."),
            ("host", (0.77, 0.06, 0.73, 0.05), "Rough {t} worksheet, {x}. Still waiting for the fit to settle."),
            ("rv", (4.87, 0.31, "m/s"), "Blue team stands by its independently adopted K of {x} for {t}."),
        ),
    ),
    _Log(
        "Plover-24",
        "replacement",
        (3.53, 0.17),
        (18.7, 1.8),
        ("GEFD", "CEFD"),
        ("G replaces C", "C replaces G"),
        (
            ("period", (11.642, 0.023, "d"), "Fold of {t} from the test bench, {x}. Never signed."),
            ("depth", (0.094, 0.006, "%"), "I pulled the {x} point for {t} after seeing the bad column."),
            ("host", (1.13, 0.02, 1.17, 0.04), "Fibre fit on {t} gave {x}. Signed erratum says {edit}."),
            ("rv", (4.54, 0.33, "m/s"), "Line mask fixed. Final velocity semi-amplitude for {t} is {x}."),
            ("period", (11.729, 0.005, "d"), "Published interval on the {t} page is {x}."),
            ("depth", (839, 28, "ppm"), "Adopted {t} depth {x} on the good part of the chip."),
            ("host", (1.07, 0.03, 1.09, 0.03), "Wide slit on {t}. We entered {x} before the erratum."),
            ("rv", (3.67, 0.49, "m/s"), "Wrong line list. The {t} velocity fit at {x} was binned."),
        ),
    ),
    _Log(
        "Sanderling-8",
        "replacement",
        (2.24, 0.13),
        (9.17, 1.02),
        ("FEAC", "FGAC"),
        ("G gave way to E", "E gave way to G"),
        (
            ("depth", (665, 27, "ppm"), "The {t} transit ledger has the corrected dip of {x}."),
            ("rv", (2.89, 0.47, "m/s"), "Low signal year for {t}. Our tentative K was {x}."),
            ("rv", (3.32, 0.24, "m/s"), "Combined seasons on {t} signed off at K = {x}."),
            ("host", (0.87, 0.05, 0.91, 0.05), "Old scale on {t}, {x}. Ruled out by the new distance."),
            ("period", (143.72, 0.09, "h"), "Short clock for {t}, {x}. In the adopted revision {edit}."),
            ("host", (0.81, 0.04, 0.78, 0.02), "Distance in hand. We adopted {x} for {t}."),
            ("period", (6.183, 0.004, "d"), "Long clock for {t}, entered at {x} on the same timing card."),
            ("depth", (0.058, 0.004, "%"), "Still chasing a background jump in this {x} dip near {t}."),
        ),
    ),
    _Log(
        "Spindrift-19",
        "replacement",
        (2.91, 0.21),
        (14.2, 1.2),
        ("CADE", "CAHE"),
        ("D in place of H", "H in place of D"),
        (
            ("period", (9.813, 0.003, "d"), "We kept the full season ephemeris for {t}, {x}."),
            ("rv", (4.11, 0.65, "m/s"), "Visitor's run on {t} gave a bound only, K below {x}."),
            ("host", (1.01, 0.03, 0.98, 0.03), "These are the signed stellar values for {t}, {x}."),
            ("depth", (0.00072, 0.00004, "fraction"), "Broad band loss filed for {t} at {x} of total flux."),
            ("rv", (3.81, 0.29, "m/s"), "The accepted orbit on {t} has a semi-amplitude of {x}."),
            ("host", (1.21, 0.04, 1.32, 0.06), "Those numbers in the {t} folder belong to a standard, {x}."),
            ("period", (235.8, 0.4, "h"), "Uncorrected {t} clock. Its {x} never cleared review."),
            ("depth", (788, 31, "ppm"), "Red filter on {t} gave {x}. Final photometry carries {edit}."),
        ),
    ),
    _Log(
        "Slipway-74",
        "replacement",
        (4.08, 0.27),
        (22.5, 2.4),
        ("AEBH", "AEBD"),
        ("D out, H in", "H out, D in"),
        (
            ("host", (1.19, 0.05, 1.26, 0.04), "For {t} the grid solution now in use is {x}."),
            ("depth", (891, 42, "ppm"), "Scatter settled down. Our signed {t} depth is {x}."),
            ("period", (19.104, 0.03, "d"), "Seasonal alias of {t}, {x}, eliminated by the late visit."),
            ("rv", (5.16, 0.44, "m/s"), "Single order K for {t} went into the first circular as {x}."),
            ("period", (20.173, 0.009, "d"), "Agreed timing solution at {t} follows a {x} cycle."),
            ("host", (1.24, 0.08, 1.33, 0.09), "One corner of the {t} grid gave {x}. Trial run only."),
            ("depth", (0.102, 0.009, "%"), "Fog on the window. We threw out this {x} transit of {t}."),
            ("rv", (4.65, 0.31, "m/s"), "Full spectrum of {t}, K = {x}. Velocity amendment signed, {edit}."),
        ),
    ),
    _Log(
        "Glassfloat-27",
        "ambiguity",
        (1.78, 0.12),
        (6.95, 0.63),
        ("-BCG", "FBCG"),
        ("could be either star", "is the circled star"),
        (
            ("host", (0.71, 0.06, 0.69, 0.05), "Abandoned our first estimate for {t}, {x}. Flux was mixed."),
            ("period", (4.558, 0.002, "d"), "Clock adopted from the resolved visits to {t}, {x}."),
            ("depth", (602, 34, "ppm"), "Depth on the {t} light curve is final at {x}."),
            ("rv", (3.57, 0.62, "m/s"), "For {t} we only had a noise ceiling of {x} that night."),
            ("period", (108.5, 0.6, "h"), "Draft fold of {t}, {x}. The night assistant struck it out."),
            ("host", (0.69, 0.03, 0.66, 0.02), "Adopted {x} for the circled star. On this double chart {t} {edit}."),
            ("rv", (3.27, 0.25, "m/s"), "Accepted K from resolved spectra of {t} is {x}."),
            ("depth", (0.081, 0.007, "%"), "The star across the gap from {t} dims by {x}."),
        ),
    ),
    _Log(
        "Longshore-16",
        "ambiguity",
        (3.26, 0.18),
        (16.9, 1.6),
        ("BHFC", "B-FC"),
        ("alone matches its header", "is one of two possible matches"),
        (
            ("depth", (986, 45, "ppm"), "There was dew during {t}. The {x} dip is still under review."),
            ("host", (1.03, 0.02, 1.06, 0.03), "We went with the seismic scale for {t}, {x}."),
            ("rv", (4.22, 0.23, "m/s"), "Velocity group closed the {t} file with K = {x}."),
            ("period", (12.863, 0.012, "d"), "Old {t} period {x} folded on a gap. Now off the books."),
            ("host", (1.11, 0.08, 1.19, 0.05), "Broadband sketch of {t}, {x}. Never got past draft."),
            ("depth", (0.077, 0.002, "%"), "Clean visit to {t}. The release lists a loss of {x}."),
            ("rv", (0.0036, 0.0005, "km/s"), "Double peak in the correlation. K of {x} for {t} vetoed."),
            ("period", (12.138, 0.006, "d"), "Adopted period on the loose strip is {x}. Here {t} {edit}."),
        ),
    ),
    _Log(
        "Shingle-63",
        "ambiguity",
        (2.68, 0.15),
        (13.7, 1.3),
        ("FH-D", "FHBD"),
        ("might be either source in the blend", "is the source marked with a tick"),
        (
            ("host", (0.93, 0.06, 0.94, 0.05), "Trial spectrum of {t} before cleaning, {x}. Never adopted."),
            ("depth", (752, 19, "ppm"), "Depth agreed for the ticked source, {x}. Here {t} {edit}."),
            ("period", (8.145, 0.007, "d"), "The {x} rhythm came from the other star on the {t} chart."),
            ("rv", (4.49, 0.29, "m/s"), "Our final K for {t} with a separate sky fibre was {x}."),
            ("rv", (4.93, 0.53, "m/s"), "Sky subtraction failed, so we lost this K of {x} for {t}."),
            ("host", (0.89, 0.02, 0.88, 0.03), "Calibrated spectrum of {t}. Signed values are {x}."),
            ("depth", (0.087, 0.006, "%"), "Suspect depth on the {t} guide frames, {x}. Still on hold."),
            ("period", (192.38, 0.05, "h"), "The {t} timings settled on an interval of {x}."),
        ),
    ),
    _Log(
        "Tidepool-12",
        "ambiguity",
        (3.08, 0.19),
        (15.3, 1.5),
        ("GCHD", "GCH-"),
        ("is the star in the slit", "could be either of the slit candidates"),
        (
            ("host", (1.08, 0.06, 1.17, 0.05), "Distance error spoiled this fit to {t}, {x}. Discarded."),
            ("depth", (851, 47, "ppm"), "Draft reduction of {t} gives {x}. Sky model unfinished."),
            ("period", (10.309, 0.004, "d"), "For {t} the current calendar uses a spacing of {x}."),
            ("rv", (4.26, 0.34, "m/s"), "Slit run signed off at K = {x}. On the acquisition frame {t} {edit}."),
            ("period", (5.15, 0.02, "d"), "Alternating depths killed the {x} solution on {t}."),
            ("rv", (5.71, 0.48, "m/s"), "Only an upper bound on the {t} semi-amplitude here, {x}."),
            ("host", (0.99, 0.04, 1.04, 0.03), "Adopted stellar scale with the new distance for {t}, {x}."),
            ("depth", (738, 25, "ppm"), "Sky fit stable. Catalogued transit depth for {t} is {x}."),
        ),
    ),
    _Log(
        "Shoal-45",
        "source_mapping",
        (2.47, 0.13),
        (10.7, 0.82),
        ("EGHA", "BGHA"),
        ("outer", "inner"),
        (
            ("rv", (3.61, 0.19, "m/s"), "Current semi-amplitude from both seasons of {t} is {x}."),
            ("host", (0.87, 0.03, 0.84, 0.02), "Inner pair member adopted at {x}. The {edit} member is {t}."),
            ("period", (5.316, 0.013, "d"), "Someone copied the trial {t} orbit at {x}. Still unsigned."),
            ("depth", (0.083, 0.006, "%"), "Focus drift. We lost the {t} transit measuring {x}."),
            ("host", (0.94, 0.03, 0.92, 0.03), "Outer member of that pair has signed parameters of {x}."),
            ("rv", (3.23, 0.42, "m/s"), "First season alone gave K = {x} for {t}. Retired after merger."),
            ("period", (5.409, 0.002, "d"), "Complete {t} timing series adopted at {x}."),
            ("depth", (637, 22, "ppm"), "Sharp frames of {t} now in the catalogue at a loss of {x}."),
        ),
    ),
    _Log(
        "Spar-92",
        "source_mapping",
        (3.81, 0.25),
        (20.6, 1.9),
        ("DABE", "DGBE"),
        ("ochre", "violet"),
        (
            ("period", (15.536, 0.007, "d"), "Ochre strip in the timing book. Orbit settled at {x}."),
            ("depth", (883, 34, "ppm"), "The {t} page went to press with a transit drop of {x}."),
            ("rv", (5.26, 0.46, "m/s"), "K = {x} for {t} if the lamp held. That check is pending."),
            ("host", (1.17, 0.04, 1.2, 0.03), "We signed the infrared solution for {t}, {x}."),
            ("rv", (4.72, 0.24, "m/s"), "Final {t} orbit from the stable run has K = {x}."),
            ("depth", (0.099, 0.007, "%"), "Stray light. Our early {x} for {t} was dropped."),
            ("period", (358.47, 0.12, "h"), "Violet strip adopted at {x}. Of the two stars {t} has {edit} ink."),
            ("host", (1.23, 0.06, 1.29, 0.07), "These {t} numbers, {x}, were only a starting guess."),
        ),
    ),
    _Log(
        "Ebbtide-84",
        "source_mapping",
        (2.15, 0.16),
        (8.52, 0.74),
        ("FACD", "FAED"),
        ("pier", "dune"),
        (
            ("period", (4.873, 0.001, "d"), "At {t} the period now on file is {x}."),
            ("host", (0.8, 0.04, 0.82, 0.05), "Guide fibre calibration on {t} failed. We cut this fit, {x}."),
            ("depth", (704, 23, "ppm"), "Pier field depth adopted at {x}. Our pointing for {t} was {edit}."),
            ("rv", (3.83, 0.32, "m/s"), "Final joint orbit of {t} has velocity semi-amplitude {x}."),
            ("depth", (0.065, 0.003, "%"), "Dune field in the same log has a signed dip of {x}."),
            ("host", (0.76, 0.03, 0.74, 0.02), "Direct spectrum approved for {t}, {x}."),
            ("rv", (4.63, 0.55, "m/s"), "Low counts during the {t} visit. Only a cap on K at {x}."),
            ("period", (118.7, 0.7, "h"), "Rough clock of {x} on the old {t} card. Since crossed off."),
        ),
    ),
    _Log(
        "Leeward-68",
        "source_mapping",
        (3.57, 0.22),
        (18.2, 1.5),
        ("DHCF", "DHCA"),
        ("hook", "loop"),
        (
            ("rv", (4.52, 0.27, "m/s"), "Loop in the margin. The orbit with that mark is final at K = {x}."),
            ("host", (1.18, 0.07, 1.22, 0.06), "Secondary across the lane from {t} is listed at {x}."),
            ("depth", (0.086, 0.003, "%"), "For {t} we agreed on a depth of {x} in summed light."),
            ("host", (1.12, 0.04, 1.15, 0.03), "The primary at {t} is on file with {x}."),
            ("period", (16.92, 0.02, "d"), "Light from a neighbouring source. {x} struck from {t}."),
            ("rv", (3.98, 0.26, "m/s"), "Hook orbit adopted at K = {x}. The key pairs {t} with the {edit}."),
            ("depth", (809, 38, "ppm"), "Ragged ingress on {t}. We set aside the {x} reading."),
            ("period", (16.438, 0.005, "d"), "Clean timing file for {t} signed with period {x}."),
        ),
    ),
)


def _record(letter: str, note: tuple, target: str, edit: str) -> dict:
    kind, data, text = note
    if kind == "host":
        mass, dm, radius, dr = data
        measurement = f"{mass} ± {dm} Msun, {radius} ± {dr} Rsun"
    else:
        value, error, unit = data
        measurement = f"{value} ± {error} {unit}"
    return {"id": letter, "kind": kind, "data": list(data), "text": text.format(t=target, x=measurement, edit=edit)}


def transfer_pairs() -> list[dict]:
    """Return adjacent counterfactuals as independent records in fixed page order."""
    rows = []
    for log in _LOGS:
        pair = f"field-{log.target}"
        for side, (edit, answer) in enumerate(zip(log.edits, log.answers, strict=True)):
            rows.append(
                {
                    "id": f"{pair}-{side}",
                    "pair": pair,
                    "target": log.target,
                    "scenario": log.scenario,
                    "notes": [_record(ascii_uppercase[i], note, log.target, edit) for i, note in enumerate(log.notes)],
                    "claims": {"radius": list(log.radius), "mass": list(log.mass)},
                    "answer": list(answer),
                }
            )
    return rows
