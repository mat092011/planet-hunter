"""Independent survey vocabularies for the direct notes and the cross-referenced decisions."""

from typing import NamedTuple


class Language(NamedTuple):
    catalogues: tuple[str, ...]
    sources: tuple[str, ...]
    fields: tuple[str, str, str, str]
    layouts: tuple[str, ...]
    accepted: tuple[str, ...]
    rejected: tuple[str, ...]
    tentative: tuple[str, ...]
    limit: tuple[str, ...]
    reported: tuple[str, ...]
    replace: tuple[str, ...]
    tie: tuple[tuple[str, str], ...]
    review: tuple[tuple[str, str], ...]
    match: tuple[str, ...]


TRAIN = Language(
    ("Arca", "Thole", "Viv", "Ney", "Senta", "Lum", "Asra", "Ald"),
    ("Red", "Violet", "Aqua", "Black", "Blue", "Amber", "Pink", "Green", "Tan", "White", "Grey", "Peach"),
    ("stellar fit", "orbital period", "transit depth", "RV semi-amplitude"),
    (
        "{source} reduction of {star} gives {field} {value}. {status}.",
        "{star} | {source} | {field} {value} | {status}.",
        "{status}. The {source} team measured {value} for the {field} of {star}.",
        "For {star} we have {field} {value} from {source}. {status}.",
        "{source} quotes {value} as the {field} of {star}. {status}.",
        "{field} from {source}, {value} for {star}. {status}.",
    ),
    (
        "Final",
        "This is the value we use",
        "Approved",
        "Signed off",
        "Our group endorses it",
        "Publication uses this fit",
        "Retained",
        "This value stands",
        "The panel chose this solution",
        "Adopted",
        "Passed all quality checks",
        "Current best fit",
    ),
    (
        "Retracted",
        "We dropped this solution",
        "No longer in use",
        "Withdrawn after review",
        "Superseded",
        "The group rejected this fit",
        "The committee ruled this out",
        "We struck it from the release",
        "A calibration error invalidated it",
    ),
    ("Unconfirmed", "Pending approval", "Tentative", "We have yet to adopt it", "Provisional only", "Under review"),
    ("Upper bound only", "We saw no signal and give a limit", "Non-detection", "Ceiling only", "Only an upper limit"),
    ("See the decision note", "Submitted to the board", "The separate review governs this result", "See decision"),
    (
        "The board adopted {winner} alone.",
        "We retain {winner} and withdraw {loser}.",
        "Only {winner} passed the review.",
        "The team rejected {loser}, leaving the other fit in use.",
        "Of these two {field} solutions, {loser} was dropped and {winner} chosen.",
        "The pipeline comparison favoured {winner} as the sole final fit.",
        "The {field} panel accepted only {winner}.",
        "The panel discarded {loser}. The board adopted the other {field} result.",
    ),
    (
        ("Only {winner} passed.", "Both {winner} and {loser} passed and remain current."),
        ("We selected {winner} alone.", "We selected {winner} and {loser} jointly, without priority."),
        ("We rule out {loser} in favour of {winner}.", "We give {loser} and {winner} equal approval."),
        ("The panel ratified {winner} alone.", "The panel ratified both {winner} and {loser}."),
    ),
    (
        ("We approved {winner}.", "We withheld approval from {winner}."),
        ("The review of {winner} passed.", "The review of {winner} is incomplete."),
        ("The team chose {winner} for publication.", "The team rejected {winner}."),
        ("The board signed off on {winner}.", "The board has yet to sign off on {winner}."),
    ),
    (
        "The source in {location} is {star}.",
        "The slit map links {location} to {star}.",
        "We identify {star} as the object in {location}.",
        "A new position match places {star} in {location}.",
    ),
)

VARIED = TRAIN._replace(
    fields=("host mass and radius", "orbit duration", "light curve depth", "stellar reflex speed K"),
    layouts=(
        "{source} reported {field} {value} when observing {star}. {status}.",
        "From the {source} log for {star}, {field} amounts to {value}. {status}.",
        "For {star} the {source} result was {value} in {field}. {status}.",
        "{status}. The {field} measured by {source} on {star} was {value}.",
        "{source} observed {star} and obtained {value} for {field}. {status}.",
        "{star} / {field} {value} / lab {source} / {status}.",
    ),
    accepted=(
        "This is the working estimate",
        "Included in the main table",
        "Certified for release",
        "The editors kept this measurement",
        "Our final analysis retains this result",
        "The collaboration backed this result",
        "The decision was to accept",
        "Admissible",
    ),
    rejected=(
        "Subsequent revisions supersede this entry",
        "The analysis excludes this result",
        "Rejected on technical grounds",
        "We vetoed it",
        "No longer supported",
        "The original authors withdrew this",
    ),
    tentative=("Only for discussion", "Still unsigned", "Tentative pending reduction", "Awaiting a ruling"),
    limit=("We can quote only a ceiling", "A bound without a signal", "Upper limit, no signal"),
    reported=("It requires a separate decision", "Status depends on the panel", "The adjudication record decides"),
    replace=(
        "The referee dismissed {loser}, so its competitor is our sole estimate.",
        "The final paper uses {winner}. The editors excluded {loser}.",
        "The signed release names {winner} as the only admissible {field} measurement.",
        "The {field} comparison eliminated {loser}. Its counterpart got the approval.",
        "The adopted {field} comes from {winner} alone.",
        "The observers chose {winner} after excluding {loser}.",
        "A revision disqualified {loser} and made the alternative definitive.",
        "The decision went against {loser}. Only the remaining {field} fit stays in effect.",
    ),
    tie=(
        ("{winner} is our only choice.", "{winner} and {loser} are both valid choices of equal status."),
        ("{loser} lost the vote to {winner}.", "{loser} and {winner} both won approval without priority."),
        ("Our list keeps {winner} only.", "Our list keeps {winner} and {loser} on equal terms."),
        ("The authors retain only {winner}.", "The authors retain {winner} together with {loser}, both in use."),
    ),
    review=(
        ("The board admitted {winner}.", "The board denied admission to {winner}."),
        ("The chair granted permission for {winner}.", "The chair refused permission for {winner}."),
        ("The reviewer accepted {winner}.", "The reviewer declined {winner}."),
        ("The review cleared {winner} for use.", "The review has yet to clear {winner} for use."),
    ),
    match=(
        "A second look identifies the star in {location} as {star}.",
        "We can trace the observation at {location} to {star}.",
        "The guide log shows that {star} fell into {location}.",
        "The registration team found {star} inside {location}.",
    ),
)

DEV = Language(
    ("Pax", "Dara"),
    ("Ash", "Elm", "Fir", "Beech", "Holly", "Oak", "Pine", "Cedar", "Yew", "Rowan"),
    ("host solution", "cycle length", "eclipse depth", "K"),
    (
        "{source} found the {field} to be {value} in {star}. {status}.",
        "Under {star}, {source} lists {field} as {value}. {status}.",
    ),
    ("This is the reference fit", "The value is official", "The catalogue took this result"),
    ("Removed from the list", "We rescinded this result", "Disqualified"),
    ("Still in draft", "Awaiting a decision"),
    ("This is a ceiling without a detection", "A limit is all we can give"),
    ("Subject to a separate verdict", "Use the review minutes for status"),
    (
        "The reviewers left only {winner} on the adoption list.",
        "A veto removed {loser}. Its rival now supplies our {field}.",
    ),
    (
        ("Only {winner} is official.", "Both {loser} and {winner} are official, with no ranking."),
        ("We publish {winner} exclusively.", "We publish {loser} alongside {winner} with equal standing."),
    ),
    (
        ("We have clearance for {winner}.", "We lack clearance for {winner}."),
        ("The outcome for {winner} was positive.", "The outcome for {winner} was negative."),
    ),
    ("Photometry ties {location} specifically to {star}.", "{star} occupies {location} on the corrected map."),
)

TEST = Language(
    ("Rosk", "Meru", "Belan"),
    ("Delta", "Beta", "Theta", "Gamma", "Sigma", "Mu", "Lambda", "Iota", "Alpha", "Kappa", "Omicron"),
    ("stellar parameters", "period of revolution", "fractional light loss", "Doppler semi-amplitude"),
    (
        "The {field} for {star} from the {source} group comes to {value}. {status}.",
        "{star}, according to {source}, has {field} {value}. {status}.",
        "{status}. In the {source} data the {field} of {star} is {value}.",
    ),
    ("The reduction has our endorsement", "We stand by this number", "The signed catalogue uses it", "It holds"),
    ("We no longer accept this", "The authors pulled this entry", "A new reduction has displaced it"),
    ("Nobody has signed this yet", "Confirmation is outstanding", "The panel deferred judgment"),
    ("Just a bound in the absence of a detection", "No detection so this is a maximum", "A one-sided limit"),
    ("The minutes determine its standing", "Refer to the ruling elsewhere in these notes"),
    (
        "The referees picked {winner} over {loser} for the final table.",
        "In the {field} dispute, {loser} was struck out. The alternative became official.",
        "After the vote {winner} alone represents the {field} in the release.",
    ),
    (
        ("{winner} alone got the nod.", "{winner} and {loser} both got the nod and neither takes precedence."),
        ("Only {winner} survived scrutiny.", "{loser} survived scrutiny alongside {winner}. Both count equally."),
        ("We endorse {winner} to the exclusion of {loser}.", "We endorse {winner} as well as {loser} equally."),
    ),
    (
        ("The directors authorised {winner}.", "The directors declined to authorise {winner}."),
        ("{winner} made the definitive list.", "{winner} remains on the waiting list."),
        ("We have the required signature for {winner}.", "We are missing the required signature for {winner}."),
    ),
    (
        "The pointing solution assigns {location} to {star}.",
        "Inspection of the finder chart shows {star} at {location}.",
        "On the revised chart, {location} contains {star}.",
    ),
)
