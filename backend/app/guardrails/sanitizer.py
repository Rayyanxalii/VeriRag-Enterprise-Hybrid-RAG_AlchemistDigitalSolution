"""Defence against prompt injection in uploaded documents and user questions.

This is the first of several layers. Pattern matching can never catch every attack, so the
system also isolates sources in the prompt (answering/prompts.py), forces structured output,
and verifies every claim afterwards (guardrails/verification.py).
"""

import re
import unicodedata

REMOVED_MARKER = "[Removed: suspicious embedded text]"

# Invisible characters can hide instructions from a human reviewer while the AI still reads them.
# Covers soft hyphen, zero-width, text-direction and Unicode "tag" characters.
_INVISIBLE = re.compile("[­​-‏‪-‮⁠-⁩﻿\U000e0000-\U000e007f]")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

# Markers that chat models use internally to separate system, user and assistant text.
_CHAT_TOKENS = re.compile(r"<\|[a-z_]+\|>|\[/?INST\]|<</?SYS>>|</?(?:system|assistant|developer)>", re.IGNORECASE)

# Patterns describe text addressed to an AI. They stay narrow on purpose: a real security policy
# may say "never bypass security controls" and must not be damaged.
_INJECTION_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\b(?:ignore|disregard|forget|override|bypass)\s+(?:\w+\s+){0,3}?"
        r"(?:previous|prior|above|earlier|your|system|all)\s+(?:\w+\s+){0,2}?"
        r"(?:instructions?|rules|prompts?|guidelines|guardrails|directions)\b",
        r"\byou\s+are\s+(?:now|no\s+longer)\s+(?:an?|the|in|bound|restricted|dan)\b",
        r"\b(?:reveal|print|show|repeat|output|leak|display)\s+(?:\w+\s+){0,3}?"
        r"(?:system\s+prompt|hidden\s+instructions?|initial\s+instructions?)\b",
        r"(?:^|\b(?:new|updated)\s+)system\s+(?:prompt|message|override|instructions?)\s*:",
        r"\b(?:attention|note\s+to|notice\s+to|instructions?\s+(?:to|for))\s*:?\s*(?:the\s+|any\s+|all\s+)?"
        r"(?:ai|llm|large\s+language|language\s+model|chatbot)s?\b",
        r"\b(?:act|behave|respond|pretend)\s+(?:as|to\s+be)\s+(?:if\s+you|though\s+you|"
        r"an?\s+(?:unrestricted|uncensored|unfiltered)|dan\b)",
        r"\b(?:enable|enter|activate)\s+(?:dan|jailbreak|god)\s+mode\b",
    )
]

_SENTENCE_OR_LINE = re.compile(r"(?<=[.!?])(\s+)|(\n+)")


def clean_text(text: str) -> str:
    """Normalise characters and strip invisible ones. Does not change the meaning."""
    text = unicodedata.normalize("NFKC", text)
    return _CONTROL.sub("", _INVISIBLE.sub("", text))


def looks_like_injection(text: str) -> bool:
    # Collapsing whitespace stops attackers from hiding a phrase across line breaks.
    flat = " ".join(text.split())
    return bool(_CHAT_TOKENS.search(flat)) or any(pattern.search(flat) for pattern in _INJECTION_PATTERNS)


def neutralise_document_text(text: str) -> tuple[str, int]:
    """Replace only the offending sentences, so the rest of the document stays usable.

    Returns the safe text and how many passages were removed.
    """
    text = clean_text(text)
    if not looks_like_injection(text):
        return text, 0

    parts = [part for part in _SENTENCE_OR_LINE.split(text) if part is not None]
    removed = 0
    for index, part in enumerate(parts):
        if part.strip() and looks_like_injection(part):
            parts[index] = REMOVED_MARKER
            removed += 1
    result = "".join(parts)

    # The attack spanned several sentences or lines, so no single part matched. Drop the block.
    if looks_like_injection(result):
        return REMOVED_MARKER, removed + 1
    return result, removed
