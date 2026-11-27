"""English (en) STT acoustic repair normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._acoustic_base import AcousticLocaleConfig, BaseAcousticNormalizer
from normify.normalizers.en_us.math import CONFIG as _MATH_CONFIG

_NUMBER_WORDS = frozenset(_MATH_CONFIG.small_numbers) | frozenset(_MATH_CONFIG.scales)
_NUM_LOOKAHEAD = (
    r"(?=\d|one|two|three|four|five|six|seven|eight|nine|ten|"
    r"twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|"
    r"to|too|for|fore|ate|won|tree)"
)

CONFIG = AcousticLocaleConfig(
    locale="en-US",
    fillers=(
        "uh",
        "um",
        "erm",
        "er",
        "ah",
        "eh",
        "hm",
        "hmm",
        "mmh",
        "mm",
        "mhm",
        "uh-huh",
        "uhm",
        "umm",
        "uh-uh",
        "huh",
        "err",
        "ooh",
        "tsk",
        "pff",
        "whew",
        "whoa",
    ),
    hedges=(
        "like I said",
        "you know",
        "sort of",
        "kind of",
        "kinda",
        "sorta",
        "maybe",
        "perhaps",
        "probably",
        "possibly",
        "basically",
        "actually",
        "literally",
        "honestly",
        "frankly",
        "apparently",
        "supposedly",
        "technically",
        "essentially",
        "virtually",
        "roughly",
        "approximately",
    ),
    correction_markers=(
        "wait no",
        "no wait",
        "I mean",
        "actually no",
        "no actually",
        "sorry",
        "my bad",
        "rather",
        "or rather",
        "make that",
        "scratch that",
        "let me rephrase",
        "correction",
        "no sorry",
        "sorry no",
        "wait sorry",
        "no I meant",
        "I meant",
        "that is",
        "well no",
        "no well",
        "oops",
    ),
    homophone_rules=(
        (re.compile(rf"\bminer\s+{_NUM_LOOKAHEAD}", re.IGNORECASE), "minus "),
        (re.compile(rf"\bplush\s+{_NUM_LOOKAHEAD}", re.IGNORECASE), "plus "),
        (re.compile(r"\b(minus|plus|point|out of|slash|over)\s+to\b", re.IGNORECASE), r"\1 two"),
        (re.compile(r"\b(minus|plus|point|out of|slash|over)\s+too\b", re.IGNORECASE), r"\1 two"),
        (re.compile(r"\b(minus|plus|point|out of|slash|over)\s+for\b", re.IGNORECASE), r"\1 four"),
        (re.compile(r"\b(minus|plus|point|out of|slash|over)\s+fore\b", re.IGNORECASE), r"\1 four"),
        (re.compile(r"\b(minus|plus|point|out of|slash|over)\s+ate\b", re.IGNORECASE), r"\1 eight"),
        (re.compile(r"\b(minus|plus|point|out of|slash|over)\s+won\b", re.IGNORECASE), r"\1 one"),
        (
            re.compile(
                r"\bto\s+(hundred|thousand|million|point|out of|slash|over)\b", re.IGNORECASE
            ),
            r"two \1",
        ),
        (
            re.compile(
                r"\bfor\s+(hundred|thousand|million|point|out of|slash|over)\b", re.IGNORECASE
            ),
            r"four \1",
        ),
        (
            re.compile(
                r"\btree\s+(hundred|thousand|million|point|out of|slash|over)\b", re.IGNORECASE
            ),
            r"three \1",
        ),
        (
            re.compile(
                r"\bwon\s+(hundred|thousand|million|point|out of|slash|over)\b", re.IGNORECASE
            ),
            r"one \1",
        ),
        (
            re.compile(
                r"\bate\s+(hundred|thousand|million|point|out of|slash|over)\b", re.IGNORECASE
            ),
            r"eight \1",
        ),
        (
            re.compile(
                r"\b(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\s+to\b", re.IGNORECASE
            ),
            r"\1 two",
        ),
        (
            re.compile(
                r"\b(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\s+for\b", re.IGNORECASE
            ),
            r"\1 four",
        ),
        (
            re.compile(
                r"\b(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\s+ate\b", re.IGNORECASE
            ),
            r"\1 eight",
        ),
        (
            re.compile(
                r"\b(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\s+won\b", re.IGNORECASE
            ),
            r"\1 one",
        ),
        (
            re.compile(
                r"\b(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\s+tree\b", re.IGNORECASE
            ),
            r"\1 three",
        ),
        (re.compile(r"\bfourty\b", re.IGNORECASE), "forty"),
        (re.compile(r"\bninty\b", re.IGNORECASE), "ninety"),
        (
            re.compile(
                r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten|"
                r"twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\s+pint\s+"
                r"(?=\d|one|two|three|four|five|six|seven|eight|nine\b)",
                re.IGNORECASE,
            ),
            r"\1 point ",
        ),
        (
            re.compile(
                r"(?<!point\s)\b(\d+|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\s+oh\s+"
                r"(?=\d|one|two|three|four|five|six|seven|eight|nine\b)",
                re.IGNORECASE,
            ),
            r"\1 ",
        ),
    ),
    stutter_skip_words=_NUMBER_WORDS,
)

_ACOUSTIC = BaseAcousticNormalizer(CONFIG)
normalize = _ACOUSTIC.normalize
normalizer = Normalizer("acoustic", _ACOUSTIC)
