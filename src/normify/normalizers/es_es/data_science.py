"""Spanish data_science normalizer."""

from __future__ import annotations

from normify.normalizer import Normalizer
from normify.normalizers._data_science_base import (
    BaseDataScienceNormalizer,
    DataScienceLocaleConfig,
)

ES_DATA_SCIENCE_CONFIG = DataScienceLocaleConfig(
    locale="es-ES",
    p_value_words=("valor p", "p-valor", "p-value", "p value"),
    r_squared_words=("r cuadrado", "r-cuadrado", "r-squared", "r squared"),
    chi_squared_words=("chi cuadrado", "chi-cuadrado", "ji cuadrado"),
    ci_words=("intervalo de confianza", "de confianza", "ic", "ci"),
    f1_words=("puntuación f1", "f1 score", "f1"),
    z_score_words=("puntuación z", "z-score", "z score"),
    comparison_map={
        "menor o igual que": "<=",
        "mayor o igual que": ">=",
        "menor que": "<",
        "por debajo de": "<",
        "mayor que": ">",
        "por encima de": ">",
        "igual a": "=",
    },
    hyperparam_map={
        "tasa de aprendizaje": "lr",
        "learning rate": "lr",
        "lr": "lr",
        "tamaño de lote": "batch_size",
        "batch size": "batch_size",
        "épocas": "epochs",
        "epochs": "epochs",
        "dropout": "dropout",
        "weight decay": "weight_decay",
    },
    non_data_science_contexts=(
        r"\balta\s+precisión\b",
        r"\bbosque\s+(?:verde|nacional)\b",
    ),
)

_NORMALIZER = BaseDataScienceNormalizer(ES_DATA_SCIENCE_CONFIG)
extract_spans = _NORMALIZER.extract_spans
normalize = _NORMALIZER.normalize
normalizer = Normalizer("data_science", _NORMALIZER)
