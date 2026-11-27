"""Chinese (zh) STT acoustic repair normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._acoustic_base import AcousticLocaleConfig, BaseAcousticNormalizer

_ZH_NUM = r"[零一二两三四五六七八九十百千万亿\d]"
_ZH_POS_NUM = r"[一二两三四五六七八九十百千万亿\d]"

CONFIG = AcousticLocaleConfig(
    locale="zh-CN",
    fillers=(
        "嗯",
        "呃",
        "啊",
        "哦",
        "唉",
        "哎",
        "诶",
        "咳",
        "哼",
        "嘛",
        "呗",
        "呢",
        "啦",
        "呀",
        "哇",
        "嘶",
        "唔",
        "额",
        "哈",
        "哎呀",
    ),
    hedges=(
        "就是说",
        "那个",
        "就是",
        "大概",
        "可能",
        "或许",
        "也许",
        "差不多",
        "基本上",
        "事实上",
        "实际上",
        "老实说",
        "说实话",
        "怎么说呢",
        "这么说吧",
        "好像",
        "似乎",
        "左右",
        "大约",
        "一般",
        "反正",
    ),
    correction_markers=(
        "不对",
        "应该是",
        "我的意思是",
        "不是",
        "我说错了",
        "重来",
        "更正",
        "纠正",
        "抱歉",
        "不好意思",
        "对不起",
        "等一下",
        "等等",
        "不对不对",
        "说错了",
        "准确地说",
        "换句话说",
        "确切地说",
        "不不",
        "错了",
        "改一下",
    ),
    homophone_rules=(
        (re.compile(rf"({_ZH_NUM})电([零一二三四五六七八九\d])"), r"\1点\2"),
        (re.compile(rf"({_ZH_NUM})店([零一二三四五六七八九\d])"), r"\1点\2"),
        (re.compile(rf"付(?={_ZH_POS_NUM})"), "负"),
        (re.compile(rf"副(?={_ZH_POS_NUM})"), "负"),
        (re.compile(rf"({_ZH_NUM})笔({_ZH_NUM})"), r"\1比\2"),
        (re.compile(rf"({_ZH_NUM})彼({_ZH_NUM})"), r"\1比\2"),
        (re.compile(rf"({_ZH_POS_NUM})分只({_ZH_POS_NUM})"), r"\1分之\2"),
        (re.compile(rf"({_ZH_POS_NUM})份之({_ZH_POS_NUM})"), r"\1分之\2"),
        (re.compile(rf"({_ZH_POS_NUM})分知({_ZH_POS_NUM})"), r"\1分之\2"),
        (re.compile(r"([一二两三四五六七八九])摆(?=[零一二两三四五六七八九十])"), r"\1百"),
        (re.compile(r"([一二两三四五六七八九])柏(?=[零一二两三四五六七八九十])"), r"\1百"),
        (re.compile(r"([一二两三四五六七八九])签(?=[零一二两三四五六七八九十百])"), r"\1千"),
        (re.compile(r"([一二两三四五六七八九])迁(?=[零一二两三四五六七八九十百])"), r"\1千"),
        (
            re.compile(r"([一二两三四五六七八九十百千])弯(?=[零一二两三四五六七八九十百千])"),
            r"\1万",
        ),
        (
            re.compile(r"([一二两三四五六七八九十百千])湾(?=[零一二两三四五六七八九十百千])"),
            r"\1万",
        ),
        (
            re.compile(r"([一二两三四五六七八九十百千万])意(?=[零一二两三四五六七八九十百千万])"),
            r"\1亿",
        ),
        (
            re.compile(r"([一二两三四五六七八九十百千万])义(?=[零一二两三四五六七八九十百千万])"),
            r"\1亿",
        ),
        (re.compile(r"([一二两三四五六七八九])石([零一二三四五六七八九])"), r"\1十\2"),
        (re.compile(r"([一二两三四五六七八九])时([零一二三四五六七八九])"), r"\1十\2"),
        (re.compile(r"([百千万亿])林([一二两三四五六七八九])"), r"\1零\2"),
    ),
    is_cjk=True,
)

_ACOUSTIC = BaseAcousticNormalizer(CONFIG)
normalize = _ACOUSTIC.normalize
normalizer = Normalizer("acoustic", _ACOUSTIC)
