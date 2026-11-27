"""Italian (it) chemistry normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._chemistry_base import BaseChemistryNormalizer, ChemistryLocaleConfig
from normify.normalizers.en_us.chemistry import _SHARED_FORMULAS

CONFIG = ChemistryLocaleConfig(
    locale="it-IT",
    formula_phrases=_SHARED_FORMULAS,
    compound_map={
        "anidride carbonica": "CO2",
        "monossido di carbonio": "CO",
        "cloruro di sodio": "NaCl",
        "acido solforico": "H2SO4",
        "acido cloridrico": "HCl",
        "acido nitrico": "HNO3",
        "ammoniaca": "NH3",
        "metano": "CH4",
        "carbonato di calcio": "CaCO3",
        "acqua ossigenata": "H2O2",
    },
    concentration_units={
        "molare": "M",
        "millimolare": "mM",
        "micromolare": "µM",
        "nanomolare": "nM",
        "moli per litro": "mol/L",
        "millimoli": "mmol",
        "moli": "mol",
        "mole": "mol",
    },
    ion_plus_words=("più", "plus", "+"),
    ion_minus_words=("meno", "minus", "-"),
    isotope_elements={
        "carbonio": "C",
        "uranio": "U",
        "cobalto": "Co",
        "iodio": "I",
        "azoto": "N",
    },
    condition_phrases={
        "temperatura e pressione standard": "STP",
    },
    non_chemistry_contexts=(
        re.compile(r"\bbicchiere\s+d'acqua\b", re.IGNORECASE),
        re.compile(r"\bdente\s+molare\b", re.IGNORECASE),
    ),
)

_CHEMISTRY = BaseChemistryNormalizer(CONFIG)
normalizer = Normalizer("chemistry", _CHEMISTRY)
normalize = _CHEMISTRY.normalize
