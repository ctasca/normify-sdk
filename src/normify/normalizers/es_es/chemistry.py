"""Spanish (es) chemistry normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._chemistry_base import BaseChemistryNormalizer, ChemistryLocaleConfig
from normify.normalizers.en_us.chemistry import _SHARED_FORMULAS

CONFIG = ChemistryLocaleConfig(
    locale="es-ES",
    formula_phrases=_SHARED_FORMULAS,
    compound_map={
        "dióxido de carbono": "CO2",
        "monóxido de carbono": "CO",
        "cloruro de sodio": "NaCl",
        "ácido sulfúrico": "H2SO4",
        "ácido clorhídrico": "HCl",
        "ácido nítrico": "HNO3",
        "amoníaco": "NH3",
        "metano": "CH4",
        "carbonato de calcio": "CaCO3",
        "peróxido de hidrógeno": "H2O2",
    },
    concentration_units={
        "molar": "M",
        "milimolar": "mM",
        "micromolar": "µM",
        "nanomolar": "nM",
        "moles por litro": "mol/L",
        "milimoles": "mmol",
        "moles": "mol",
        "mol": "mol",
    },
    ion_plus_words=("más", "mas", "plus", "+"),
    ion_minus_words=("menos", "minus", "-"),
    isotope_elements={
        "carbono": "C",
        "uranio": "U",
        "cobalto": "Co",
        "yodo": "I",
        "nitrógeno": "N",
    },
    condition_phrases={
        "temperatura y presión estándar": "STP",
    },
    non_chemistry_contexts=(re.compile(r"\bvaso\s+de\s+agua\b", re.IGNORECASE),),
)

_CHEMISTRY = BaseChemistryNormalizer(CONFIG)
normalizer = Normalizer("chemistry", _CHEMISTRY)
normalize = _CHEMISTRY.normalize
