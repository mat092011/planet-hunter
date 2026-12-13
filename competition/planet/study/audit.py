"""Audit prompt, target and measurement reuse across every split and the original training data."""

from collections import Counter, defaultdict

from competition.planet.evidence import question
from competition.planet.observations import build_pairs
from competition.planet.train import TRAIN_PAIRS, TRAIN_SEED


def disjointness(splits: dict[str, list[dict]]) -> dict:
    """Compare entire sets of measured quantities after discarding all names, ordering, status and IDs."""
    targets = set()
    prompts = set()
    notes = set()
    signatures = set()
    overlap = defaultdict(set)
    legacy = build_pairs("train", TRAIN_PAIRS, TRAIN_SEED)
    summary = {}
    for split, rows in {"legacy_train": legacy, **splits}.items():
        local = {}
        local_prompts = set()
        local_notes = set()
        local_targets = set()
        max_shared = 0
        for row in rows:
            text = question(row)
            target = row["target"]
            note_texts = {note["text"] for note in row["notes"]}
            signature = frozenset((n["kind"], *n["data"]) for n in row["notes"])
            pair = row["pair"]
            if len(signature) != len(row["notes"]) or len(note_texts) != len(row["notes"]):
                raise ValueError(f"Duplicated measurement in {pair}")
            if text in prompts or text in local_prompts or target in targets or notes & note_texts:
                raise ValueError(f"Repeated prompt or cross-split text in {pair}")
            if signature in signatures or (pair in local and local[pair] != signature):
                raise ValueError(f"Repeated or inconsistent measurement set in {pair}")
            local[pair] = signature
            local_prompts.add(text)
            local_notes.update(note_texts)
            local_targets.add(target)
            shared = Counter(key for value in signature for key in overlap[value])
            max_shared = max(max_shared, max(shared.values(), default=0))
        if len(set(local.values())) != len(local) or len(local_targets) != len(local) or len(rows) != len(local) * 2:
            raise ValueError(f"Expected two versions per unique system in {split}")
        if max_shared > 1:
            raise ValueError(f"At least two measurements recur together across splits in {split}")
        summary[split] = {
            "unique_prompts": len(local_prompts),
            "unique_systems": len(local),
            "unique_note_texts": len(local_notes),
            "most_measurements_shared_with_one_earlier_system": max_shared,
        }
        signatures.update(local.values())
        prompts.update(local_prompts)
        targets.update(local_targets)
        notes.update(local_notes)
        for key, signature in local.items():
            for value in signature:
                overlap[value].add((split, key))
    return summary
