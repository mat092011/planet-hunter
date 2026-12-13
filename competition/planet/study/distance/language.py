"""Distinct prose for the two synthetic splits of the matched placement experiment."""

from typing import NamedTuple


class Language(NamedTuple):
    catalogues: tuple[str, ...]
    sources: tuple[str, ...]
    panels: tuple[str, ...]
    names: tuple[str, ...]
    layouts: tuple[str, ...]
    approved: tuple[str, ...]
    excluded: tuple[str, ...]
    conditions: tuple[tuple[str, str], ...]
    accept_if: tuple[str, ...]
    exclude_if: tuple[str, ...]
    observation: tuple[str, ...]
    endorsement: tuple[str, ...]
    ruling: tuple[str, ...]


TRAIN = Language(
    ("Avern", "Birren", "Cado", "Dumas", "Elven", "Fira", "Galem", "Haras"),
    ("Anders", "Bolan", "Carra", "Dorel", "Edar", "Fritz", "Gigi", "Hessel", "Ira", "Kalo", "Lia", "Myra"),
    ("Orchard", "Mill", "River", "Lodge", "Orchid", "Shore", "Cloud", "Summit", "Elm", "Pine", "Cave", "Oval"),
    ("stellar solution", "orbital period", "transit depth", "RV semi-amplitude"),
    (
        "{author} logged {value} for the {field} of {target}. {status}",
        "For {target}, {author} finds the {field} to be {value}. {status}",
        "{status} The {field} in the report from {author} for {target} is {value}.",
        "{author} on {target}. The {field} came to {value}. {status}",
        "At {target} we have {field} {value} from {author}. {status}",
        "{author} entered {value} as the {field} of {target}. {status}",
        "{target}, {field} from {author}. {status} The reported value is {value}.",
        "My estimate for the {field} of {target} is {value}, signed by {author}. {status}",
        "Data sheet for {target}. {author} reports {field} {value}. {status}",
        "Filed by {author}, {target}. {status} This {field} is {value}.",
    ),
    (
        "The observers adopted this value.",
        "Final result, approved for use.",
        "Use this reduction in the catalogue.",
        "This is the accepted measurement.",
        "We kept this fit.",
        "The group signed off on the result.",
        "Use this entry.",
        "The team confirmed this measurement.",
        "Keep this result regardless of the other reduction.",
        "Our approved publication uses this fit.",
    ),
    (
        "We withdrew this value.",
        "Do not use this reduction.",
        "The fit is provisional.",
        "Rejected after a check on the raw files.",
        "Exclude this estimate.",
        "The result failed review.",
        "Not approved for the catalogue.",
        "Our group voted against using this entry.",
        "This is still a trial measurement.",
        "A calibration error invalidated this result.",
    ),
    (
        ("the guide lock held", "the guide lock failed"),
        ("the source was isolated", "there was a blend"),
        ("the offset was corrected", "the offset was left in"),
        ("the star was on the east chip", "the star was on the west chip"),
        ("the lamp was stable", "the lamp was unstable"),
        ("the fibre was changed", "the fibre was unchanged"),
        ("the visit started before dawn", "the visit started after dawn"),
        ("the aperture included the companion", "the aperture excluded the companion"),
        ("the temperature rose", "the temperature fell"),
        ("the coverage was complete", "the coverage was partial"),
        ("the timing run was continuous", "the timing run had a gap"),
        ("the mask was wide", "the mask was narrow"),
        ("the mirror passed inspection", "the mirror failed inspection"),
        ("the control sample agreed", "the control sample disagreed"),
        ("the seeing was poor", "the seeing was good"),
        ("the team used a fixed aperture", "the team used a moving aperture"),
        ("the bias was measured", "the bias was assumed"),
        ("the comparison star varied", "the comparison star remained constant"),
        ("the reduction used blue light", "the reduction used red light"),
        ("the data came from winter", "the data came from summer"),
    ),
    (
        "Use this fit if {state}. Otherwise discard it.",
        "This result is adopted exactly when {state}.",
        "Accept this entry if {state}, and only then.",
        "If {state}, keep this entry. If not, leave it out.",
        "The group made approval conditional on whether {state}. Use it if so.",
        "This result is current if and only if {state}.",
        "We keep this measurement when {state}, and reject it otherwise.",
        "Approval applies exactly in the case where {state}.",
    ),
    (
        "Withdraw this result if {state}. Otherwise keep it.",
        "This result stands unless {state}.",
        "If {state}, reject this entry. Keep it in all other cases.",
        "Our adoption is revoked only when {state}.",
        "We approve this fit except in the case where {state}.",
        "Keep this measurement unless {state}.",
    ),
    (
        "Regarding the {field}, {state}.",
        "The check for the {field} established that {state}.",
        "I can confirm that {state} for the {field}.",
        "The log for the {field} shows that {state}.",
        "After review of the {field}, we found that {state}.",
        "A correction to the {field} notes says {state}.",
        "The observers responsible for the {field} confirm that {state}.",
        "The controlling fact for the {field} is that {state}.",
    ),
    (
        "The {panel} panel approved this result.",
        "The {panel} panel voted for this fit.",
        "This is the recommendation of the {panel} panel.",
        "The {panel} panel chose this reduction.",
        "The {panel} panel endorsed this value.",
    ),
    (
        "Only the {panel} panel can decide the {field}.",
        "Follow the {panel} panel alone when choosing the {field}.",
        "The {panel} panel has final authority over the {field}.",
        "The ruling of the {panel} panel takes precedence on the {field}.",
        "Our release uses the {panel} panel's choice for the {field}.",
    ),
)

TEST = Language(
    ("Ivalo", "Jalen", "Korin", "Lyren"),
    ("Neri", "Olma", "Palo", "Quinn", "Rana", "Silas", "Teo", "Uma", "Vera", "Wen", "Yuri", "Zhen"),
    ("Bay", "Glade", "Grove", "Drift", "Field", "Ford", "Peak", "Rock", "Ridge", "Stem"),
    ("host parameters", "orbit duration", "eclipse depth", "Doppler amplitude"),
    (
        "On the {target} card, {author} supplied {value} as the {field}. {status}",
        "{status} It is {author}'s entry of {value} for the {field} at {target}.",
        "Night report on {target} from {author}. {field} {value}. {status}",
        "A determination of {value} is on file for the {field} at {target} under {author}. {status}",
    ),
    (
        "Put this one in the release.",
        "The catalogue carries this determination.",
        "Authorized by the review board.",
        "The observers ratified this number.",
    ),
    (
        "Our journal marks the result as void.",
        "The committee declined to certify this observation.",
        "Only a working hypothesis.",
        "Strike this from the record.",
    ),
    (
        ("the detector was rotated", "the detector was stationary"),
        ("the shutter was slow", "the shutter was fast"),
        ("the reference frame matched", "the reference frame differed"),
        ("the flux was diluted", "the flux was undiluted"),
        ("the field lay north of the meridian", "the field lay south of the meridian"),
        ("the sequence was interrupted", "the sequence ran to completion"),
        ("the observing log was signed", "the observing log was unsigned"),
        ("the calibration came from dusk", "the calibration came from twilight flats at sunrise"),
    ),
    (
        "Should it turn out that {state}, publish this result. Otherwise drop it.",
        "This entry is usable precisely in the case that {state}.",
        "Authorize this entry when {state} and leave it off the register otherwise.",
    ),
    (
        "Ratify this unless it emerges that {state}.",
        "The sole ground for excluding this entry is that {state}. Retain it otherwise.",
        "When {state}, strike this fit off. Otherwise it belongs in the catalogue.",
    ),
    (
        "An inquiry on the {field} established the following fact, {state}.",
        "For the {field}, the night officer attests that {state}.",
        "Word arrived from the reviewers of the {field} that {state}.",
    ),
    (
        "This entry carries the seal of the {panel} commission.",
        "The {panel} commission favors this measurement.",
        "The {panel} commission selected this account.",
    ),
    (
        "The {panel} commission has the deciding vote on the {field}.",
        "Honor the {panel} commission's position over any other on the {field}.",
        "In the matter of the {field}, only the {panel} commission's decree is binding.",
    ),
)
