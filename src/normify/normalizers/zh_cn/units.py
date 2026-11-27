"""Chinese (zh) units and currencies normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._units_base import BaseUnitsNormalizer, UnitsLocaleConfig, UnitSpan

CONFIG = UnitsLocaleConfig(
    locale="zh-CN",
    currency_map={
        "美元": "$",
        "美金": "$",
        "欧元": "€",
        "英镑": "£",
        "日元": "¥",
        "人民币": "¥",
        "元": "¥",
        "瑞士法郎": "CHF",
        "卢比": "₹",
        "韩元": "₩",
        "比特币": "₿",
    },
    unit_map={
        # Speed
        "公里每小时": "km/h",
        "千米每小时": "km/h",
        "英里每小时": "mph",
        "米每秒": "m/s",
        "节": "kn",
        # Length
        "海里": "nmi",
        "公里": "km",
        "千米": "km",
        "厘米": "cm",
        "毫米": "mm",
        "微米": "µm",
        "纳米": "nm",
        "米": "m",
        "英里": "mi",
        "码": "yd",
        "英尺": "ft",
        "英寸": "in",
        # Area
        "平方公里": "km²",
        "平方千米": "km²",
        "平方米": "m²",
        "平方厘米": "cm²",
        "平方毫米": "mm²",
        "公顷": "ha",
        "英亩": "ac",
        # Volume
        "立方米": "m³",
        "立方厘米": "cm³",
        "毫升": "mL",
        "分升": "dL",
        "厘升": "cL",
        "微升": "µL",
        "升": "L",
        "加仑": "gal",
        "品脱": "pt",
        # Mass
        "吨": "t",
        "公斤": "kg",
        "千克": "kg",
        "毫克": "mg",
        "微克": "µg",
        "克": "g",
        "盎司": "oz",
        # Time
        "年": "yr",
        "个月": "mo",
        "周": "wk",
        "天": "d",
        "小时": "h",
        "分钟": "min",
        "毫秒": "ms",
        "微秒": "µs",
        "纳秒": "ns",
        "秒": "s",
        # Temperature & Angles
        "摄氏度": "°C",
        "华氏度": "°F",
        "开尔文": "K",
        "度": "°",
        # Digital & Bandwidth
        "吉比特每秒": "Gbps",
        "兆比特每秒": "Mbps",
        "千比特每秒": "Kbps",
        "拍字节": "PB",
        "太字节": "TB",
        "吉字节": "GB",
        "兆字节": "MB",
        "千字节": "KB",
        "字节": "B",
        "比特": "bit",
        # Energy & Power
        "千瓦时": "kWh",
        "瓦时": "Wh",
        "千卡": "kcal",
        "大卡": "kcal",
        "卡路里": "cal",
        "千焦": "kJ",
        "焦耳": "J",
        "兆瓦": "MW",
        "千瓦": "kW",
        "瓦特": "W",
        "瓦": "W",
        "马力": "hp",
        # Pressure
        "毫米汞柱": "mmHg",
        "百帕": "hPa",
        "千帕": "kPa",
        "帕斯卡": "Pa",
        "毫巴": "mbar",
        "标准大气压": "atm",
        "巴": "bar",
        # Frequency
        "吉赫兹": "GHz",
        "兆赫兹": "MHz",
        "千赫兹": "kHz",
        "赫兹": "Hz",
        # Electrical
        "千伏": "kV",
        "毫伏": "mV",
        "伏特": "V",
        "伏": "V",
        "毫安": "mA",
        "安培": "A",
        "兆欧": "MΩ",
        "千欧": "kΩ",
        "欧姆": "Ω",
        # Clinical / Medical
        "次每分钟": "bpm",
        "国际单位": "IU",
        "毫摩尔每升": "mmol/L",
        "毫克每分升": "mg/dL",
        "克每分升": "g/dL",
    },
    is_cjk=True,
)

_ZH_MONTH_AFTER_RE = re.compile(r"^\s*\d{1,2}\s*月")
_PRECEDING_CURRENCY_SYMBOLS: tuple[str, ...] = ("¥", "$", "€", "£", "CHF", "₹", "₩", "₿")


class ChineseUnitsNormalizer(BaseUnitsNormalizer):
    """Chinese units normalizer preserving ``YYYY年MM月`` calendar dates and avoiding double currency prefixes."""

    def extract_spans(self, text: str) -> list[UnitSpan]:
        """Extract unit spans while skipping ``年`` before ``M月`` and already-prefixed currency amounts."""
        return [
            s
            for s in super().extract_spans(text)
            if not (s.symbol == "yr" and _ZH_MONTH_AFTER_RE.match(text[s.end :]))
            and not (
                s.category == "currency"
                and text[: s.start].rstrip().endswith(_PRECEDING_CURRENCY_SYMBOLS)
            )
        ]


_UNITS = ChineseUnitsNormalizer(CONFIG)
normalize = _UNITS.normalize
normalizer = Normalizer("units", _UNITS)
