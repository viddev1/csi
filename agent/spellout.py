"""NATO phonetic spell-back for reference/container numbers.

Booking references (CW118820) and container numbers (MSCU7182204) are exactly
the kind of string that gets mangled on a phone line. Rather than trust the
LLM to spell things out consistently, this gives it a deterministic tool to
call so every confirmation sounds the same. See the "spell-back confirmation"
requirement in docs/demo-build-plan.md (Day 6-7) and the confirmation rule in
prompts.py.
"""

_NATO = {
    "A": "Alpha", "B": "Bravo", "C": "Charlie", "D": "Delta", "E": "Echo",
    "F": "Foxtrot", "G": "Golf", "H": "Hotel", "I": "India", "J": "Juliett",
    "K": "Kilo", "L": "Lima", "M": "Mike", "N": "November", "O": "Oscar",
    "P": "Papa", "Q": "Quebec", "R": "Romeo", "S": "Sierra", "T": "Tango",
    "U": "Uniform", "V": "Victor", "W": "Whiskey", "X": "X-ray", "Y": "Yankee",
    "Z": "Zulu",
}


def to_phonetic(value: str) -> str:
    """Spell out a reference/container number as NATO letters and bare digits.

    >>> to_phonetic("CW118820")
    'Charlie-Whiskey-1-1-8-8-2-0'
    """
    parts = []
    for ch in value.strip().upper():
        if ch.isalpha():
            parts.append(_NATO.get(ch, ch))
        elif ch.isdigit():
            parts.append(ch)
        # Skip anything else (spaces, hyphens already in the input) so the
        # output stays a clean, evenly-spoken sequence.
    return "-".join(parts)
