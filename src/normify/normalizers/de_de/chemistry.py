"""German (de) chemistry normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._chemistry_base import BaseChemistryNormalizer, ChemistryLocaleConfig
from normify.normalizers.en_us.chemistry import _SHARED_FORMULAS

CONFIG = ChemistryLocaleConfig(
    locale="de-DE",
    formula_phrases=_SHARED_FORMULAS,
    compound_map={
        "Kohlendioxid": "CO2",
        "Kohlenmonoxid": "CO",
        "Natriumchlorid": "NaCl",
        "Schwefelsäure": "H2SO4",
        "Salzsäure": "HCl",
        "Salpetersäure": "HNO3",
        "Ammoniak": "NH3",
        "Methan": "CH4",
        "Calciumcarbonat": "CaCO3",
        "Wasserstoffperoxid": "H2O2",
    },
    concentration_units={
        "molar": "M",
        "millimolar": "mM",
        "mikromolar": "µM",
        "nanomolar": "nM",
        "Mol pro Liter": "mol/L",
        "Millimol": "mmol",
        "Mol": "mol",
    },
    ion_plus_words=("plus", "+"),
    ion_minus_words=("minus", "-"),
    isotope_elements={
        "Kohlenstoff": "C",
        "Uran": "U",
        "Kobalt": "Co",
        "Jod": "I",
        "Iod": "I",
        "Stickstoff": "N",
    },
    condition_phrases={
        "Standardtemperatur und -druck": "STP",
    },
    non_chemistry_contexts=(re.compile(r"\bGlas\s+Wasser\b", re.IGNORECASE),),
)

_CHEMISTRY = BaseChemistryNormalizer(CONFIG)
normalizer = Normalizer("chemistry", _CHEMISTRY)
normalize = _CHEMISTRY.normalize
