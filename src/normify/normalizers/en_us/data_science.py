"""English data_science normalizer."""

from __future__ import annotations

from normify.normalizer import Normalizer
from normify.normalizers._data_science_base import (
    BaseDataScienceNormalizer,
    DataScienceLocaleConfig,
)

EN_DATA_SCIENCE_CONFIG = DataScienceLocaleConfig(
    locale="en-US",
    p_value_words=("p-value", "p value", "p val"),
    r_squared_words=("r-squared", "r squared"),
    chi_squared_words=("chi-squared", "chi squared", "chi-square", "chi square"),
    ci_words=("confidence interval", "ci"),
    f1_words=("f1 score", "f1-score", "f1"),
    z_score_words=("z-score", "z score"),
    comparison_map={
        "is less than or equal to": "<=",
        "less than or equal to": "<=",
        "is greater than or equal to": ">=",
        "greater than or equal to": ">=",
        "is less than": "<",
        "less than": "<",
        "below": "<",
        "under": "<",
        "is greater than": ">",
        "greater than": ">",
        "above": ">",
        "is equal to": "=",
        "equal to": "=",
        "equals": "=",
    },
    hyperparam_map={
        "learning rate": "lr",
        "lr": "lr",
        "batch size": "batch_size",
        "epochs": "epochs",
        "epoch": "epochs",
        "dropout": "dropout",
        "weight decay": "weight_decay",
    },
    non_data_science_contexts=(
        r"\bbatch\s+of\b",
        r"\bhigh\s+precision\b",
        r"\brecall\s+(?:the|that|when|if|meeting|name)\b",
        r"\brandom\s+forest\s+(?:walk|trail|path)\b",
    ),
)

_NORMALIZER = BaseDataScienceNormalizer(EN_DATA_SCIENCE_CONFIG)
extract_spans = _NORMALIZER.extract_spans
normalize = _NORMALIZER.normalize
normalizer = Normalizer("data_science", _NORMALIZER)
