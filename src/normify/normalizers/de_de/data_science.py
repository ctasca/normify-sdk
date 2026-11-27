"""German data_science normalizer."""

from __future__ import annotations

from normify.normalizer import Normalizer
from normify.normalizers._data_science_base import (
    BaseDataScienceNormalizer,
    DataScienceLocaleConfig,
)

DE_DATA_SCIENCE_CONFIG = DataScienceLocaleConfig(
    locale="de-DE",
    p_value_words=("p-wert", "p wert", "p-value"),
    r_squared_words=("r-quadrat", "r quadrat", "r-squared"),
    chi_squared_words=("chi-quadrat", "chi quadrat"),
    ci_words=("konfidenzintervall", "ci"),
    f1_words=("f1-wert", "f1 score", "f1"),
    z_score_words=("z-wert", "z-score", "z score"),
    comparison_map={
        "kleiner oder gleich": "<=",
        "größer oder gleich": ">=",
        "kleiner als": "<",
        "unter": "<",
        "größer als": ">",
        "über": ">",
        "gleich": "=",
    },
    hyperparam_map={
        "lernrate": "lr",
        "learning rate": "lr",
        "lr": "lr",
        "batch-größe": "batch_size",
        "batch size": "batch_size",
        "epochen": "epochs",
        "epochs": "epochs",
        "dropout": "dropout",
        "weight decay": "weight_decay",
    },
    non_data_science_contexts=(
        r"\bhohe\s+präzision\b",
        r"\bwaldspaziergang\b",
    ),
)

_NORMALIZER = BaseDataScienceNormalizer(DE_DATA_SCIENCE_CONFIG)
extract_spans = _NORMALIZER.extract_spans
normalize = _NORMALIZER.normalize
normalizer = Normalizer("data_science", _NORMALIZER)
