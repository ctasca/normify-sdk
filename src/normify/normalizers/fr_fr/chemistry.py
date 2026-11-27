"""French (fr) chemistry normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._chemistry_base import BaseChemistryNormalizer, ChemistryLocaleConfig
from normify.normalizers.en_us.chemistry import _SHARED_FORMULAS

CONFIG = ChemistryLocaleConfig(
    locale="fr-FR",
    formula_phrases=_SHARED_FORMULAS,
    compound_map={
        "dioxyde de carbone": "CO2",
        "monoxyde de carbone": "CO",
        "chlorure de sodium": "NaCl",
        "acide sulfurique": "H2SO4",
        "acide chlorhydrique": "HCl",
        "acide nitrique": "HNO3",
        "ammoniac": "NH3",
        "méthane": "CH4",
        "carbonate de calcium": "CaCO3",
        "peroxyde d'hydrogène": "H2O2",
    },
    concentration_units={
        "molaire": "M",
        "millimolaire": "mM",
        "micromolaire": "µM",
        "nanomolaire": "nM",
        "moles par litre": "mol/L",
        "millimoles": "mmol",
        "moles": "mol",
        "mole": "mol",
    },
    ion_plus_words=("plus", "+"),
    ion_minus_words=("moins", "minus", "-"),
    isotope_elements={
        "carbone": "C",
        "uranium": "U",
        "cobalt": "Co",
        "iode": "I",
        "azote": "N",
    },
    condition_phrases={
        "température et pression normales": "STP",
    },
    non_chemistry_contexts=(re.compile(r"\bdent\s+molaire\b", re.IGNORECASE),),
)

_CHEMISTRY = BaseChemistryNormalizer(CONFIG)
normalizer = Normalizer("chemistry", _CHEMISTRY)
normalize = _CHEMISTRY.normalize
