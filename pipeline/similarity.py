from __future__ import annotations

import unicodedata


def normalize_for_similarity(text: str) -> str:
    """Normalize Unicode, case, and whitespace; retain accents and punctuation."""
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def _sequence_similarity(ref: list[str] | str, hyp: list[str] | str) -> float:
    if not hyp or not ref:
        return 0.0
    if ref == hyp:
        return 1.0
    if len(ref) < len(hyp):
        ref, hyp = hyp, ref
    previous = list(range(len(hyp) + 1))
    for i, ref_item in enumerate(ref, start=1):
        current = [i]
        for j, hyp_item in enumerate(hyp, start=1):
            current.append(min(current[-1] + 1, previous[j] + 1,
                               previous[j - 1] + (ref_item != hyp_item)))
        previous = current
    return max(0.0, min(1.0, 1.0 - previous[-1] / max(len(ref), len(hyp))))


def character_similarity(reference: str, candidate: str) -> float:
    """Return normalized character-level Levenshtein similarity in [0, 1]."""
    return _sequence_similarity(normalize_for_similarity(reference), normalize_for_similarity(candidate))


def word_similarity(reference: str, candidate: str) -> float:
    """Return normalized word-level Levenshtein similarity in [0, 1]."""
    return _sequence_similarity(normalize_for_similarity(reference).split(),
                                normalize_for_similarity(candidate).split())


def similarity_grade(similarity: float, score_min: float, score_max: float) -> float:
    """Map a [0, 1] similarity linearly to the configured grade scale."""
    if score_max <= score_min:
        raise ValueError("score_max precisa ser maior que score_min.")
    bounded = max(0.0, min(1.0, float(similarity)))
    return score_min + bounded * (score_max - score_min)
