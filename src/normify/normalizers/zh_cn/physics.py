"""Chinese (zh) physics normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._physics_base import BasePhysicsNormalizer, PhysicsLocaleConfig

CONFIG = PhysicsLocaleConfig(
    locale="zh-CN",
    is_cjk=True,
    compound_units={
        "米每平方秒": "m/s^2",
        "米每秒平方": "m/s^2",
        "牛每平方米": "N/m^2",
        "焦每千克开尔文": "J/(kg·K)",
        "焦每1000克开尔文": "J/(kg·K)",
        "瓦每米开尔文": "W/(m·K)",
        "千瓦时": "kWh",
        "1000瓦时": "kWh",
    },
    si_prefixes={
        "飞": "f",
        "皮": "p",
        "纳": "n",
        "微": "µ",
        "毫": "m",
        "千": "k",
        "1000": "k",
        "兆": "M",
        "吉": "G",
        "太": "T",
    },
    base_si_units={
        "电子伏特": "eV",
        "电子伏": "eV",
        "库仑": "C",
        "特斯拉": "T",
        "秒": "s",
        "赫兹": "Hz",
        "瓦特": "W",
        "伏特": "V",
        "欧姆": "Ω",
        "焦耳": "J",
        "牛顿": "N",
        "帕斯卡": "Pa",
    },
    unit_aliases={
        "电子伏特": "eV",
        "电子伏": "eV",
        "库仑": "C",
        "韦伯": "Wb",
        "欧姆": "Ω",
        "赫兹": "Hz",
        "特斯拉": "T",
        "焦耳": "J",
        "牛顿": "N",
        "帕斯卡": "Pa",
        "安培": "A",
        "开尔文": "K",
    },
    constant_phrases={
        "光速": "c",
        "普朗克常数": "h",
        "玻尔兹曼常数": "k_B",
        "阿伏伽德罗常数": "N_A",
    },
    non_physics_contexts=(
        re.compile(r"尼古拉·?特斯拉"),
        re.compile(r"特斯拉(?:汽车|股票|股价)"),
    ),
)

_PHYSICS = BasePhysicsNormalizer(CONFIG)
normalizer = Normalizer("physics", _PHYSICS)
normalize = _PHYSICS.normalize
