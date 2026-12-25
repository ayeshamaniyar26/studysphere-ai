import re
from collections import Counter


class StudyError(ValueError):
    """A message that is safe to display to the student."""


def clean_extracted_text(text):
    return re.sub(r"(?im)^[ \t]*page \d+ of \d+[ \t]*$", "", text).strip()


def join_pages(pages, cleanup=False):
    if not cleanup:
        return "\n\n".join(pages).strip()
    rows = [page.strip().splitlines() for page in pages]
    for idx in (0, -1):
        counts = Counter(r[idx].strip() for r in rows if len(r) > 3)
        for r in rows:
            if len(r) > 3 and counts[r[idx].strip()] >= max(3, len(rows) * 0.7):
                r[idx] = ""
    return clean_extracted_text("\n\n".join("\n".join(r) for r in rows))


def excerpt(text, budget=10000):
    """Keep samples from across long inputs instead of only the beginning."""
    if len(text) <= budget:
        return text
    width = budget // 8
    return "\n[…]\n".join(
        text[i : i + width] for i in ((len(text) - width) * j // 7 for j in range(8))
    )
