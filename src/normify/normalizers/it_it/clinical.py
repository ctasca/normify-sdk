"""Italian (it) clinical vitals, spinal level, and medical term normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._clinical_base import BaseClinicalNormalizer, ClinicalLocaleConfig

CONFIG = ClinicalLocaleConfig(
    locale="it-IT",
    bp_prefixes=("pressione arteriosa", "pressione"),
    bp_over_words=("su",),
    spo2_prefixes=("saturazione ossigeno", "saturazione", "spo2"),
    hr_prefixes=("frequenza cardiaca", "polso"),
    rr_prefixes=("frequenza respiratoria",),
    temp_prefixes=("temperatura", "temp"),
    anatomy_connectors=("a",),
    term_map={
        "emocromo completo": "CBC",
        "emoglobina glicata": "HbA1c",
        "elettrocardiogramma": "ECG",
        "risonanza magnetica": "MRI",
        "tomografia computerizzata": "CT",
        "radiografia del torace": "CXR",
    },
)

_CLINICAL = BaseClinicalNormalizer(CONFIG)
normalizer = Normalizer("clinical", _CLINICAL)
normalize = _CLINICAL.normalize
