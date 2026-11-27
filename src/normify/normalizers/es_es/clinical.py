"""Spanish (es) clinical vitals, spinal level, and medical term normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._clinical_base import BaseClinicalNormalizer, ClinicalLocaleConfig

CONFIG = ClinicalLocaleConfig(
    locale="es-ES",
    bp_prefixes=("presión arterial", "presion arterial", "tensión arterial"),
    bp_over_words=("sobre",),
    spo2_prefixes=("saturación de oxígeno", "saturación", "spo2"),
    hr_prefixes=("frecuencia cardíaca", "frecuencia cardiaca", "pulso"),
    rr_prefixes=("frecuencia respiratoria",),
    temp_prefixes=("temperatura", "temp"),
    anatomy_connectors=("a",),
    term_map={
        "hemograma completo": "CBC",
        "hemoglobina glicosilada": "HbA1c",
        "electrocardiograma": "ECG",
        "resonancia magnética": "MRI",
        "tomografía computarizada": "CT",
        "radiografía de tórax": "CXR",
    },
)

_CLINICAL = BaseClinicalNormalizer(CONFIG)
normalizer = Normalizer("clinical", _CLINICAL)
normalize = _CLINICAL.normalize
