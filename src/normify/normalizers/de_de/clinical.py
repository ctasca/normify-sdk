"""German (de) clinical vitals, spinal level, and medical term normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._clinical_base import BaseClinicalNormalizer, ClinicalLocaleConfig

CONFIG = ClinicalLocaleConfig(
    locale="de-DE",
    bp_prefixes=("blutdruck",),
    bp_over_words=("zu",),
    spo2_prefixes=("sauerstoffsättigung", "sättigung", "spo2"),
    hr_prefixes=("herzfrequenz", "puls"),
    rr_prefixes=("atemfrequenz",),
    temp_prefixes=("temperatur", "temp"),
    anatomy_connectors=("bis",),
    term_map={
        "großes blutbild": "CBC",
        "hämoglobin a1c": "HbA1c",
        "elektrokardiogramm": "ECG",
        "magnetresonanztomographie": "MRI",
        "computertomographie": "CT",
        "röntgen thorax": "CXR",
    },
)

_CLINICAL = BaseClinicalNormalizer(CONFIG)
normalizer = Normalizer("clinical", _CLINICAL)
normalize = _CLINICAL.normalize
