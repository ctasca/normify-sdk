"""Italian data_science normalizer."""

from __future__ import annotations

from normify.normalizer import Normalizer
from normify.normalizers._data_science_base import (
    BaseDataScienceNormalizer,
    DataScienceLocaleConfig,
)

IT_DATA_SCIENCE_CONFIG = DataScienceLocaleConfig(
    locale="it-IT",
    p_value_words=("valore p", "p-value", "p value"),
    r_squared_words=("r quadro", "r-quadro", "r-squared", "r squared"),
    chi_squared_words=("chi quadro", "chi-quadro", "chi quadrato"),
    ci_words=("intervallo di confidenza", "di confidenza", "ci"),
    f1_words=("punteggio f1", "f1 score", "f1"),
    z_score_words=("punteggio z", "z-score", "z score"),
    comparison_map={
        "minore o uguale a": "<=",
        "maggiore o uguale a": ">=",
        "minore di": "<",
        "inferiore a": "<",
        "maggiore di": ">",
        "superiore a": ">",
        "uguale a": "=",
        "pari a": "=",
    },
    hyperparam_map={
        "tasso di apprendimento": "lr",
        "learning rate": "lr",
        "lr": "lr",
        "dimensione del batch": "batch_size",
        "batch size": "batch_size",
        "epoche": "epochs",
        "epochs": "epochs",
        "dropout": "dropout",
        "weight decay": "weight_decay",
    },
    non_data_science_contexts=(
        r"\balta\s+precisione\b",
        r"\bforesta\s+(?:verde|nera|alpina)\b",
    ),
)

_NORMALIZER = BaseDataScienceNormalizer(IT_DATA_SCIENCE_CONFIG)
extract_spans = _NORMALIZER.extract_spans
normalize = _NORMALIZER.normalize
normalizer = Normalizer("data_science", _NORMALIZER)
