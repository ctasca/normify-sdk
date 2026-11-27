"""French data_science normalizer."""

from __future__ import annotations

from normify.normalizer import Normalizer
from normify.normalizers._data_science_base import (
    BaseDataScienceNormalizer,
    DataScienceLocaleConfig,
)

FR_DATA_SCIENCE_CONFIG = DataScienceLocaleConfig(
    locale="fr-FR",
    p_value_words=("valeur p", "p-valeur", "p-value", "p value"),
    r_squared_words=("r carré", "r-carré", "r-squared", "r squared"),
    chi_squared_words=(
        "khi-deux",
        "khi deux",
        "khi-2",
        "khi 2",
        "chi-deux",
        "chi deux",
        "chi-2",
        "chi 2",
    ),
    ci_words=("intervalle de confiance", "de confiance", "ic", "ci"),
    f1_words=("score f1", "f1 score", "f1"),
    z_score_words=("score z", "z-score", "z score"),
    comparison_map={
        "inférieur ou égal à": "<=",
        "supérieur ou égal à": ">=",
        "inférieur à": "<",
        "moins de": "<",
        "supérieur à": ">",
        "plus de": ">",
        "égal à": "=",
    },
    hyperparam_map={
        "taux d'apprentissage": "lr",
        "learning rate": "lr",
        "lr": "lr",
        "taille de lot": "batch_size",
        "batch size": "batch_size",
        "époques": "epochs",
        "epochs": "epochs",
        "dropout": "dropout",
        "weight decay": "weight_decay",
    },
    non_data_science_contexts=(
        r"\bhaute\s+précision\b",
        r"\bforêt\s+(?:noire|verte)\b",
    ),
)

_NORMALIZER = BaseDataScienceNormalizer(FR_DATA_SCIENCE_CONFIG)
extract_spans = _NORMALIZER.extract_spans
normalize = _NORMALIZER.normalize
normalizer = Normalizer("data_science", _NORMALIZER)
