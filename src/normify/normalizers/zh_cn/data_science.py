"""Chinese (zh) data_science normalizer."""

from __future__ import annotations

from normify.normalizer import Normalizer
from normify.normalizers._data_science_base import (
    BaseDataScienceNormalizer,
    DataScienceLocaleConfig,
)

ZH_DATA_SCIENCE_CONFIG = DataScienceLocaleConfig(
    locale="zh-CN",
    is_cjk=True,
    p_value_words=("p值", "p-value", "p value"),
    r_squared_words=("r方", "r平方", "r-squared"),
    chi_squared_words=("卡方", "chi-squared"),
    ci_words=("置信区间", "ci"),
    f1_words=("f1分数", "f1值", "f1"),
    z_score_words=("z分数", "z-score"),
    comparison_map={
        "小于等于": "<=",
        "大于等于": ">=",
        "小于": "<",
        "低于": "<",
        "大于": ">",
        "高于": ">",
        "等于": "=",
        "为": "=",
    },
    hyperparam_map={
        "学习率": "lr",
        "learning rate": "lr",
        "lr": "lr",
        "批大小": "batch_size",
        "batch size": "batch_size",
        "训练轮数": "epochs",
        "轮数": "epochs",
        "epochs": "epochs",
        "dropout": "dropout",
        "权重衰减": "weight_decay",
    },
    non_data_science_contexts=(
        r"高精度手表",
        r"回忆起",
    ),
)

_NORMALIZER = BaseDataScienceNormalizer(ZH_DATA_SCIENCE_CONFIG)
extract_spans = _NORMALIZER.extract_spans
normalize = _NORMALIZER.normalize
normalizer = Normalizer("data_science", _NORMALIZER)
