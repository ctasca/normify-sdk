"""French (fr) clinical vitals, spinal level, and medical term normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._clinical_base import BaseClinicalNormalizer, ClinicalLocaleConfig

CONFIG = ClinicalLocaleConfig(
    locale="fr-FR",
    bp_prefixes=("tension artérielle", "tension"),
    bp_over_words=("sur",),
    spo2_prefixes=("saturation en oxygène", "saturation", "spo2"),
    hr_prefixes=("fréquence cardiaque", "pouls"),
    rr_prefixes=("fréquence respiratoire",),
    temp_prefixes=("température", "temp"),
    anatomy_connectors=("à", "a"),
    term_map={
        "numération formule sanguine": "CBC",
        "hémoglobine glyquée": "HbA1c",
        "électrocardiogramme": "ECG",
        "imagerie par résonance magnétique": "MRI",
        "tomodensitométrie": "CT",
        "radiographie thoracique": "CXR",
    },
)

_CLINICAL = BaseClinicalNormalizer(CONFIG)
normalizer = Normalizer("clinical", _CLINICAL)
normalize = _CLINICAL.normalize
