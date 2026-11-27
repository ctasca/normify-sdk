"""English (en) chemistry normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._chemistry_base import BaseChemistryNormalizer, ChemistryLocaleConfig

_SHARED_FORMULAS = {
    "h 2 o": "H2O",
    "h2o": "H2O",
    "c o 2": "CO2",
    "co2": "CO2",
    "h 2 s o 4": "H2SO4",
    "h2so4": "H2SO4",
    "n a c l": "NaCl",
    "nacl": "NaCl",
    "c h 4": "CH4",
    "ch4": "CH4",
    "n h 3": "NH3",
    "nh3": "NH3",
    "h c l": "HCl",
    "hcl": "HCl",
    "h 2 o 2": "H2O2",
    "h2o2": "H2O2",
    "c a c o 3": "CaCO3",
    "caco3": "CaCO3",
    "o 2": "O2",
    "n 2": "N2",
    "h 2": "H2",
}

CONFIG = ChemistryLocaleConfig(
    locale="en-US",
    formula_phrases=_SHARED_FORMULAS,
    compound_map={
        "carbon dioxide": "CO2",
        "carbon monoxide": "CO",
        "sodium chloride": "NaCl",
        "sulfuric acid": "H2SO4",
        "hydrochloric acid": "HCl",
        "nitric acid": "HNO3",
        "ammonia": "NH3",
        "methane": "CH4",
        "calcium carbonate": "CaCO3",
        "hydrogen peroxide": "H2O2",
    },
    concentration_units={
        "molar": "M",
        "millimolar": "mM",
        "micromolar": "µM",
        "nanomolar": "nM",
        "moles per liter": "mol/L",
        "mole per liter": "mol/L",
        "millimoles": "mmol",
        "millimole": "mmol",
        "moles": "mol",
        "mole": "mol",
    },
    ion_plus_words=("plus", "+"),
    ion_minus_words=("minus", "-"),
    isotope_elements={
        "carbon": "C",
        "uranium": "U",
        "cobalt": "Co",
        "iodine": "I",
        "tritium": "H",
        "nitrogen": "N",
    },
    condition_phrases={
        "standard temperature and pressure": "STP",
    },
    non_chemistry_contexts=(
        re.compile(r"\bglass\s+of\s+water\b", re.IGNORECASE),
        re.compile(r"\btable\s+salt\b", re.IGNORECASE),
        re.compile(r"\biron\s+gate\b", re.IGNORECASE),
        re.compile(r"\bmole\s+on\s+her\b", re.IGNORECASE),
        re.compile(r"\bmolar\s+tooth\b", re.IGNORECASE),
        re.compile(r"\bcarbon\s+copy\b", re.IGNORECASE),
    ),
)

_CHEMISTRY = BaseChemistryNormalizer(CONFIG)
normalizer = Normalizer("chemistry", _CHEMISTRY)
normalize = _CHEMISTRY.normalize
