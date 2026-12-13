"""Sealed transfer cases written separately from the training survey templates.

Each bracketed edit changes a single disposition or attribution. The four-letter keys
are manual annotations. Neither the bracketed edits nor the annotations enter prompts.
"""

import re


def _note(record: tuple, side: int) -> dict:
    letter, kind, data, report = record
    if kind == "host":
        mass, dm, radius, dr = data
        measurement = f"{mass} ± {dm} Msun and {radius} ± {dr} Rsun"
    else:
        value, error, unit = data
        measurement = f"{value} ± {error} {unit}"
    sentence = re.sub(r"\[([^|]+)\|([^\]]+)\]", lambda edit: edit[side + 1], report)
    return {"id": letter, "kind": kind, "data": list(data), "text": sentence.replace("@", measurement)}


def _pair(target, scenario, left, right, radius, mass, *records) -> list[dict]:
    pair = f"field-{target}"
    return [
        {
            "id": f"{pair}-{side}",
            "pair": pair,
            "scenario": scenario,
            "target": target,
            "notes": [_note(record, side) for record in records],
            "answer": list(answer),
            "claims": {"radius": list(radius), "mass": list(mass)},
        }
        for side, answer in enumerate((left, right))
    ]


def field_pairs() -> list[dict]:
    """Return sixteen independent pairs for the final transfer evaluation only."""
    return [
        *_pair(
            "Nacre-614",
            "replacement",
            "WJTF",
            "BJTF",
            (3.15, 0.08),
            (11.2, 0.7),
            ("T", "depth", (900, 19, "ppm"), "We retained the corrected transit depth of @ for Nacre-614."),
            ("B", "host", (1.13, 0.05, 1.24, 0.03), "First stellar fit for Nacre-614 from the wide slit gave @."),
            ("J", "period", (8.01, 0.003, "d"), "The timing group settled on @ per orbit for Nacre-614."),
            ("W", "host", (0.97, 0.04, 0.96, 0.02), "The second Nacre-614 fit, from the narrow slit, gave @."),
            (
                "F",
                "rv",
                (3.6, 0.15, "m/s"),
                "Nacre-614's RV semi-amplitude stands at @. Of the two host fits, the [first|second] was blended. Only the other was adopted.",
            ),
        ),
        *_pair(
            "Piper-82",
            "clearance",
            "A-UH",
            "ARUH",
            (1.81, 0.04),
            (8.4, 0.3),
            ("H", "rv", (0.0025, 0.0001, "km/s"), "The velocity team signed off on @ for Piper-82's K."),
            ("R", "period", (62, 0.01, "h"), "Piper-82's period of @ takes effect only if the clock audit passes."),
            (
                "U",
                "depth",
                (0.00049, 0.00002, "fraction"),
                "Piper-82 lost @ of its light in transit. That depth is final.",
            ),
            (
                "A",
                "host",
                (0.78, 0.02, 0.75, 0.02),
                "Piper-82's published stellar solution is @. The clock audit in R [is still pending|passed this morning].",
            ),
        ),
        *_pair(
            "Elan-27",
            "attribution",
            "QMPS",
            "QM-S",
            (2.12, 0.08),
            (13.7, 0.6),
            ("Q", "host", (1.04, 0.03, 1.09, 0.03), "The Elan-27 host parameters remain @."),
            (
                "P",
                "depth",
                (0.064, 0.002, "%"),
                "Transit depth @ was accepted for the source on fibre 6. The header calling it Elan-72 was unreliable.",
            ),
            (
                "S",
                "rv",
                (3.4, 0.13, "m/s"),
                "We adopted K = @ for Elan-27. The acquisition image pins fibre 6 to [Elan-27|Elan-72].",
            ),
            ("M", "period", (14.2, 0.006, "d"), "No change to the adopted orbital period of Elan-27, @."),
        ),
        *_pair(
            "Hush-9",
            "tie",
            "DLR-",
            "DLRK",
            (2.4, 0.1),
            (12.6, 0.9),
            ("L", "period", (11.6, 0.004, "d"), "Our release uses the @ cycle for Hush-9."),
            ("C", "rv", (3.8, 0.22, "m/s"), "Hush-9's optical K of @ was signed off in April."),
            ("D", "host", (0.85, 0.02, 0.84, 0.02), "The final Hush-9 stellar solution reads @."),
            (
                "K",
                "rv",
                (4.1, 0.16, "m/s"),
                "The panel adopted the infrared K of @ for Hush-9, [keeping C in force too|retiring C at the same meeting].",
            ),
            ("R", "depth", (690, 18, "ppm"), "Hush-9 has an adopted white-light depth of @."),
        ),
        *_pair(
            "Ivory-55",
            "tie",
            "XCUN",
            "-CUN",
            (3.77, 0.06),
            (6.2, 0.4),
            (
                "X",
                "host",
                (1.05, 0.02, 1.1, 0.03),
                "The group behind Ivory-55 still endorses the seismic star fit, @.",
            ),
            ("C", "period", (112, 0.02, "h"), "Ivory-55 repeats every @ in the adopted ephemeris."),
            ("N", "rv", (5.2, 0.17, "m/s"), "The Ivory-55 team stands by its RV semi-amplitude of @."),
            (
                "V",
                "host",
                (1.08, 0.04, 1.15, 0.03),
                "The independent Ivory-55 stellar solution @ [awaits endorsement|has equal standing with X].",
            ),
            ("U", "depth", (0.099, 0.003, "%"), "The new transit fit for Ivory-55 confirms the official depth of @."),
        ),
        *_pair(
            "Beryl-13",
            "attribution",
            "Z-GR",
            "ZOGR",
            (4.8, 0.1),
            (16.5, 0.4),
            ("O", "period", (22.03, 0.005, "d"), "The accepted orbital period for the western component is @."),
            ("R", "rv", (3.9, 0.17, "m/s"), "Beryl-13 has K = @ in the final catalogue."),
            (
                "G",
                "depth",
                (0.00155, 0.00003, "fraction"),
                "We adopted @ as the transit depth for Beryl-13, the [eastern|western] component. The other component is Beryl-14.",
            ),
            (
                "Z",
                "host",
                (0.94, 0.03, 0.91, 0.02),
                "Resolved spectra fix the Beryl-13 host solution at @ for this release.",
            ),
        ),
        *_pair(
            "Mica-34",
            "clearance",
            "SKUB",
            "SK-B",
            (2.19, 0.07),
            (6.9, 0.2),
            ("K", "period", (4.912, 0.001, "d"), "Mica-34's period is fixed at @ in the signed ephemeris."),
            (
                "U",
                "depth",
                (395, 14, "ppm"),
                "The PI [approved|withheld approval for] the Mica-34 transit depth of @.",
            ),
            ("B", "rv", (2.63, 0.1, "m/s"), "Mica-34's adopted RV semi-amplitude is @."),
            ("S", "host", (1.01, 0.03, 1.01, 0.02), "We retained @ for the Mica-34 host."),
        ),
        *_pair(
            "Umber-6",
            "replacement",
            "PAXY",
            "PAXS",
            (3.02, 0.12),
            (9.4, 0.4),
            ("Y", "rv", (2.5, 0.1, "m/s"), "The dry-night reduction gives Umber-6 a semi-amplitude K of @."),
            ("A", "period", (17.53, 0.006, "d"), "The Umber-6 period in use is @."),
            ("P", "host", (1.06, 0.03, 1.1, 0.03), "Final spectra put the Umber-6 star at @."),
            (
                "S",
                "rv",
                (0.0048, 0.0002, "km/s"),
                "All nights together give K = @ for Umber-6. Approval covers [Y alone|this fit alone], excluding the other reduction.",
            ),
            (
                "X",
                "depth",
                (0.12, 0.003, "%"),
                "The Umber-6 transit team adopted @. Only the duration remains provisional.",
            ),
        ),
        *_pair(
            "Opal-71",
            "clearance",
            "-MZW",
            "BMZW",
            (3.46, 0.09),
            (4.2, 0.3),
            ("M", "period", (6.25, 0.002, "d"), "Timing settled the orbital period of Opal-71 at @."),
            (
                "B",
                "host",
                (0.91, 0.02, 0.9, 0.02),
                "Our Opal-71 host fit of @ needs both leads' signatures to become official. The first is on file.",
            ),
            (
                "W",
                "rv",
                (4.9, 0.19, "m/s"),
                "Opal-71's final K is @. For B the second lead [requested more spectra before signing|signed yesterday].",
            ),
            ("Z", "depth", (1240, 27, "ppm"), "The adopted depth of Opal-71's transits remains @."),
        ),
        *_pair(
            "Orlo-42",
            "tie",
            "E-FV",
            "EKFV",
            (1.8, 0.05),
            (7.4, 0.3),
            (
                "F",
                "depth",
                (0.00083, 0.00002, "fraction"),
                "The Orlo-42 team approved a fractional transit depth of @.",
            ),
            (
                "I",
                "period",
                (9.002, 0.002, "d"),
                "The ground-based period @ for Orlo-42 [remains adopted alongside K|has been superseded by K].",
            ),
            ("V", "rv", (2.52, 0.11, "m/s"), "Our reference RV semi-amplitude for Orlo-42 remains @."),
            (
                "K",
                "period",
                (216.2, 0.04, "h"),
                "Orlo-42's satellite period @ is adopted regardless of the ground fit.",
            ),
            ("E", "host", (0.92, 0.04, 0.95, 0.02), "The host entry for Orlo-42 is final at @."),
        ),
        *_pair(
            "Quill-3",
            "replacement",
            "NAWT",
            "NAJT",
            (4.5, 0.1),
            (20.2, 1.1),
            ("T", "rv", (0.0044, 0.0002, "km/s"), "K for Quill-3 remains fixed at @ in the public fit."),
            ("J", "depth", (743, 17, "ppm"), "The small aperture gives a Quill-3 depth of @."),
            ("N", "host", (1.15, 0.03, 1.22, 0.03), "Quill-3's host retains its adopted mass and radius of @."),
            (
                "W",
                "depth",
                (0.115, 0.002, "%"),
                "The wide aperture gives @ for the same transit. Only the [wide|small] aperture passed review and entered the catalogue.",
            ),
            ("A", "period", (21.9, 0.001, "d"), "We adopted @ as Quill-3's orbital period."),
        ),
        *_pair(
            "Larch-7b",
            "attribution",
            "FLCD",
            "FLC-",
            (2.13, 0.05),
            (9.8, 0.5),
            ("C", "depth", (0.042, 0.001, "%"), "Larch-7b has a final depth of @."),
            ("D", "rv", (3.05, 0.14, "m/s"), "The adopted RV semi-amplitude @ belongs to the inner planet."),
            (
                "L",
                "period",
                (9.74, 0.002, "d"),
                "The [inner|outer] planet, Larch-7b, has a confirmed period of @. The other planet is Larch-7c.",
            ),
            ("F", "host", (1.02, 0.03, 0.96, 0.03), "The stellar fit retained for Larch-7b is @."),
        ),
        *_pair(
            "Cove-88",
            "attribution",
            "WJAT",
            "-JAT",
            (2.93, 0.08),
            (5.3, 0.4),
            ("W", "host", (1.07, 0.03, 1.08, 0.03), "The adopted stellar parameters @ carry the old label Cove-88."),
            ("A", "depth", (620, 12, "ppm"), "For Cove-88 we kept @ as the transit depth."),
            ("T", "rv", (4.75, 0.15, "m/s"), "The final RV semi-amplitude of Cove-88 is @."),
            (
                "J",
                "period",
                (77.9, 0.01, "h"),
                "Cove-88's period is final at @. The revised astrometry maps W alone to [Cove-88|the unrelated Cove-89].",
            ),
        ),
        *_pair(
            "Vireo-17",
            "replacement",
            "QEBH",
            "QTBH",
            (3.91, 0.1),
            (7.4, 0.3),
            ("Q", "host", (0.82, 0.02, 0.86, 0.02), "The published host solution for Vireo-17 is @."),
            ("E", "period", (5.15, 0.002, "d"), "The short candidate orbit of Vireo-17 repeats every @."),
            ("B", "depth", (0.00174, 0.00004, "fraction"), "Vireo-17 has an adopted transit depth of @."),
            (
                "T",
                "period",
                (10.3, 0.004, "d"),
                "The long candidate gives @ for Vireo-17. Follow-up ruled out the [long|short] alias, leaving the other as the sole adopted period.",
            ),
            ("H", "rv", (3.1, 0.13, "m/s"), "The accepted K of Vireo-17 is @."),
        ),
        *_pair(
            "Tern-93",
            "tie",
            "UC-M",
            "UCDM",
            (3.6, 0.07),
            (11.6, 0.4),
            ("D", "depth", (0.078, 0.002, "%"), "The Tern-93 transit depth @ still has full approval."),
            ("M", "rv", (2.92, 0.13, "m/s"), "Tern-93's velocity semi-amplitude of @ is in force."),
            (
                "X",
                "depth",
                (802, 15, "ppm"),
                "For the same Tern-93 passband the independent fit gave @. It [also has full approval|is still under review].",
            ),
            ("C", "period", (13.07, 0.004, "d"), "Tern-93 has a confirmed period of @."),
            ("U", "host", (1.17, 0.03, 1.19, 0.02), "The authors retained @ as the Tern-93 stellar solution."),
        ),
        *_pair(
            "Bay-28",
            "clearance",
            "NPD-",
            "NPDH",
            (1.45, 0.05),
            (5.2, 0.25),
            (
                "H",
                "rv",
                (1.75, 0.16, "m/s"),
                "Bay-28's fit gave K = @. After the activity check the committee [authorized only an upper limit|adopted the fitted amplitude].",
            ),
            ("N", "host", (0.88, 0.03, 0.87, 0.02), "The Bay-28 star has approved parameters of @."),
            ("P", "period", (12.78, 0.003, "d"), "Bay-28's period of @ is final."),
            ("D", "depth", (320, 12, "ppm"), "Bay-28's transit depth remains approved at @."),
        ),
    ]
