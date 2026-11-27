"""Chinese (zh) clinical vitals, spinal level, and medical term normalizer."""

from normify.normalizer import Normalizer
from normify.normalizers._clinical_base import BaseClinicalNormalizer, ClinicalLocaleConfig

CONFIG = ClinicalLocaleConfig(
    locale="zh-CN",
    bp_prefixes=("血压",),
    bp_over_words=("比",),
    spo2_prefixes=("血氧饱和度", "血氧", "spo2"),
    hr_prefixes=("心率", "脉搏"),
    rr_prefixes=("呼吸频率",),
    temp_prefixes=("体温",),
    anatomy_connectors=("到", "至"),
    term_map={
        "血常规": "CBC",
        "糖化血红蛋白": "HbA1c",
        "心电图": "ECG",
        "核磁共振": "MRI",
        "计算机断层扫描": "CT",
        "胸片": "CXR",
    },
    is_cjk=True,
)

_CLINICAL = BaseClinicalNormalizer(CONFIG)
normalizer = Normalizer("clinical", _CLINICAL)
normalize = _CLINICAL.normalize
