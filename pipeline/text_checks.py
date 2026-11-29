from __future__ import annotations

LOOP_RATIO = 0.4
LOOP_MIN_NGRAMS = 20


def repeat_ratio(text: str | None, n: int = 3) -> float | None:
    """Share of repeated word n-grams; degenerate generation loops push it toward 1."""
    words = (text or "").split()
    ngrams = [tuple(words[i:i + n]) for i in range(len(words) - n + 1)]
    if not ngrams:
        return None
    return 1 - len(set(ngrams)) / len(ngrams)


def is_loop(text: str | None) -> bool:
    ratio = repeat_ratio(text)
    return ratio is not None and len((text or "").split()) - 2 >= LOOP_MIN_NGRAMS and ratio > LOOP_RATIO
