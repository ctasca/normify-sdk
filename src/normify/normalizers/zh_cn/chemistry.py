"""Chinese (zh) chemistry normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._chemistry_base import BaseChemistryNormalizer, ChemistryLocaleConfig
from normify.normalizers.en_us.chemistry import _SHARED_FORMULAS

CONFIG = ChemistryLocaleConfig(
    locale="zh-CN",
    is_cjk=True,
    formula_phrases=_SHARED_FORMULAS,
    compound_map={
        "二氧化碳": "CO2",
        "2氧化碳": "CO2",
        "一氧化碳": "CO",
        "1氧化碳": "CO",
        "氯化钠": "NaCl",
        "硫酸": "H2SO4",
        "盐酸": "HCl",
        "硝酸": "HNO3",
        "氨气": "NH3",
        "甲烷": "CH4",
        "碳酸钙": "CaCO3",
        "过氧化氢": "H2O2",
    },
    concentration_units={
        "摩尔每升": "mol/L",
        "毫摩尔": "mmol",
        "微摩尔": "µM",
        "毫摩尔每升": "mM",
        "摩尔": "mol",
    },
    ion_plus_words=("正", "plus", "+"),
    ion_minus_words=("负", "minus", "-"),
    isotope_elements={
        "碳": "C",
        "铀": "U",
        "钴": "Co",
        "碘": "I",
        "氮": "N",
    },
    condition_phrases={
        "标准状况": "STP",
    },
    non_chemistry_contexts=(re.compile(r"一杯水"),),
)

_CHEMISTRY = BaseChemistryNormalizer(CONFIG)
normalizer = Normalizer("chemistry", _CHEMISTRY)
normalize = _CHEMISTRY.normalize
