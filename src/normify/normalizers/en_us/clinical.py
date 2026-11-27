"""English (en) clinical vitals, spinal level, and medical term normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._clinical_base import BaseClinicalNormalizer, ClinicalLocaleConfig

CONFIG = ClinicalLocaleConfig(
    locale="en-US",
    bp_prefixes=("blood pressure", "bp"),
    bp_over_words=("over",),
    spo2_prefixes=("oxygen saturation", "o2 sat", "spo2", "sat"),
    hr_prefixes=("heart rate", "pulse", "hr"),
    rr_prefixes=("respiratory rate", "resp rate", "rr"),
    temp_prefixes=("temperature", "temp"),
    anatomy_connectors=("to", "through"),
    term_map={
        "complete blood count": "CBC",
        "hemoglobin a1c": "HbA1c",
        "electrocardiogram": "ECG",
        "magnetic resonance imaging": "MRI",
        "computed tomography": "CT",
        "chest x-ray": "CXR",
        "chest x ray": "CXR",
        "basic metabolic panel": "BMP",
        "comprehensive metabolic panel": "CMP",
    },
)

_CLINICAL = BaseClinicalNormalizer(CONFIG)
normalizer = Normalizer("clinical", _CLINICAL)
normalize = _CLINICAL.normalize
