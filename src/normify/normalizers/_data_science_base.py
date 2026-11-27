"""Shared data_science normalizer engine parameterized per locale."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Literal

from pydantic import Field

from normify.normalizers._base import (
    BaseLocaleConfig,
    ScopedMathNormalizerMixin,
)
from normify.normalizers._base import (
    alt_pattern as _alt,
)
from normify.normalizers._base import (
    overlaps as _overlaps,
)
from normify.normalizers.schemas import BaseSpan

_CONTEXT_DEPENDENT_ACRONYMS: frozenset[str] = frozenset({"rag", "mae", "lora"})
_ML_CONTEXT_CUES_RE = re.compile(
    r"(?:\b(?:using|with|pipeline|sistema|adattamento|avec|mit|con|model|llm|fine[\s-]?tun\w*|adapter|retrieval|eval\w*|metric|loss|error|score|batch|epoch\w*)\b|使用)",
    re.IGNORECASE,
)

_CANONICAL_ML_ACRONYMS: dict[str, str] = {
    "llm": "LLM",
    "llms": "LLMs",
    "nlp": "NLP",
    "rag": "RAG",
    "lora": "LoRA",
    "qlora": "QLoRA",
    "cnn": "CNN",
    "rnn": "RNN",
    "lstm": "LSTM",
    "gru": "GRU",
    "pca": "PCA",
    "umap": "UMAP",
    "t-sne": "t-SNE",
    "tsne": "t-SNE",
    "xgboost": "XGBoost",
    "lightgbm": "LightGBM",
    "pytorch": "PyTorch",
    "scikit-learn": "scikit-learn",
    "sklearn": "scikit-learn",
    "relu": "ReLU",
    "gelu": "GELU",
    "sgd": "SGD",
    "adamw": "AdamW",
    "onnx": "ONNX",
    "fp32": "FP32",
    "fp16": "FP16",
    "bf16": "BF16",
    "int8": "INT8",
    "int4": "INT4",
    "cuda": "CUDA",
    "gpu": "GPU",
    "tpu": "TPU",
    "etl": "ETL",
    "roc-auc": "ROC-AUC",
    "roc auc": "ROC-AUC",
    "auc": "AUC",
    "rmse": "RMSE",
    "mae": "MAE",
    "mape": "MAPE",
    "iqr": "IQR",
}


class StatMetricSpan(BaseSpan):
    """Structured statistical or evaluation metric span (e.g., ``p < 0.05``, ``R² = 0.94``)."""

    kind: Literal["stat_metric"] = "stat_metric"
    rendered: str = Field(min_length=1)

    def format(self) -> str:
        """Render canonical statistical metric."""
        return self.rendered


class HyperparamSpan(BaseSpan):
    """Structured ML hyperparameter or decoding setting span (e.g., ``lr=1e-4``, ``batch_size=32``)."""

    kind: Literal["hyperparam"] = "hyperparam"
    rendered: str = Field(min_length=1)

    def format(self) -> str:
        """Render canonical hyperparameter assignment."""
        return self.rendered


class MlAcronymSpan(BaseSpan):
    """Structured ML/DL or quantization acronym span (e.g., ``LLM``, ``LoRA``, ``FP16``)."""

    kind: Literal["ml_acronym"] = "ml_acronym"
    acronym: str = Field(min_length=1)

    def format(self) -> str:
        """Render canonical ML/DL acronym."""
        return self.acronym


class DataScienceLocaleConfig(BaseLocaleConfig):
    """Declarative locale configuration for :class:`BaseDataScienceNormalizer`."""

    is_cjk: bool = False
    p_value_words: tuple[str, ...]
    r_squared_words: tuple[str, ...]
    chi_squared_words: tuple[str, ...]
    ci_words: tuple[str, ...]
    f1_words: tuple[str, ...]
    z_score_words: tuple[str, ...]
    comparison_map: dict[str, str]
    hyperparam_map: dict[str, str]
    acronym_aliases: dict[str, str] = Field(default_factory=dict)
    non_data_science_contexts: tuple[str, ...] = ()


_NUM_RE = r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?%?"


class BaseDataScienceNormalizer(ScopedMathNormalizerMixin[BaseSpan]):
    """Shared statistical metrics, hyperparameters, and ML acronym normalizer."""

    def __init__(self, config: DataScienceLocaleConfig) -> None:
        self.config = config
        self._math_fn: Callable[[str], str] | None = None
        self._math_loaded = False

        self._neg_res = tuple(
            re.compile(pat, re.IGNORECASE) for pat in config.non_data_science_contexts
        )

        # Comparison operators (multi-word spoken phrases sorted longest-first)
        cmp_keys = tuple(config.comparison_map.keys())
        cmp_alt = _alt(cmp_keys)
        cmp_sym = r"(?:<=|>=|<|>|=)"
        self._cmp_group = f"(?:{cmp_sym}|{cmp_alt})"

        wb_l = "" if config.is_cjk else r"(?<!\w)"
        wb_r = "" if config.is_cjk else r"(?!\w)"

        self._p_val_re = re.compile(
            rf"{wb_l}(?:{_alt(config.p_value_words)})\s*(?:({self._cmp_group})\s*)?({_NUM_RE}){wb_r}",
            re.IGNORECASE,
        )
        self._r2_re = re.compile(
            rf"{wb_l}(?:{_alt(config.r_squared_words)})\s*(?:({self._cmp_group})\s*)?({_NUM_RE}){wb_r}",
            re.IGNORECASE,
        )
        self._f1_re = re.compile(
            rf"{wb_l}(?:{_alt(config.f1_words)})\s*(?:({self._cmp_group})\s*)?({_NUM_RE}){wb_r}",
            re.IGNORECASE,
        )
        self._eval_metric_re = re.compile(
            rf"{wb_l}(roc[\s-]+auc|auc|rmse|mae|mape)\s*(?:({self._cmp_group})\s*)?({_NUM_RE}){wb_r}",
            re.IGNORECASE,
        )
        self._ci_re = re.compile(
            rf"{wb_l}(\d+(?:\.\d+)?)\s*(?:%|percent|per\s+cento|pour\s+cent|prozent|por\s+ciento)\s*(?:{_alt(config.ci_words)}){wb_r}",
            re.IGNORECASE,
        )
        self._chi2_re = re.compile(
            rf"{wb_l}(?:{_alt(config.chi_squared_words)}){wb_r}",
            re.IGNORECASE,
        )
        self._z_score_re = re.compile(
            rf"{wb_l}(?:{_alt(config.z_score_words)}){wb_r}",
            re.IGNORECASE,
        )

        hp_alt = _alt(tuple(config.hyperparam_map.keys()))
        self._hp_re = re.compile(
            rf"{wb_l}({hp_alt})\s*(?:=|:)?\s*({_NUM_RE}){wb_r}",
            re.IGNORECASE,
        )
        self._topk_re = re.compile(
            rf"{wb_l}top[\s-]+([kp])(?:\s*(?:=|:)?\s*(\d+(?:\.\d+)?))?{wb_r}",
            re.IGNORECASE,
        )

        self._acronyms: dict[str, str] = {
            **_CANONICAL_ML_ACRONYMS,
            **{k.lower(): v for k, v in config.acronym_aliases.items()},
        }
        acr_alt = _alt(tuple(self._acronyms.keys()))
        acr_wb_l = r"(?<![A-Za-z0-9_])" if config.is_cjk else r"(?<!\w)"
        acr_wb_r = r"(?![A-Za-z0-9_])" if config.is_cjk else r"(?!\w)"
        self._acronym_re = re.compile(rf"{acr_wb_l}({acr_alt}){acr_wb_r}", re.IGNORECASE)

    def _resolve_cmp(self, raw_cmp: str | None, default: str = "=") -> str:
        if not raw_cmp:
            return default
        stripped = re.sub(r"\s+", " ", raw_cmp.strip().lower())
        if stripped in ("<", ">", "<=", ">=", "="):
            return stripped
        return self.config.comparison_map.get(stripped, default)

    def _get_prepass_fn(self) -> Callable[[str], str] | None:
        return self._preprocess

    def _preprocess(self, text: str) -> str:
        math_fn = self._get_math_fn()
        if math_fn is not None:
            text = math_fn(text)
        # Normalize spoken scientific notation like "1 e minus 4" -> "1e-4"
        text = re.sub(
            r"(-?\d+(?:\.\d+)?)\s*e\s*(?:minus|\-)\s*(\d+)",
            r"\1e-\2",
            text,
            flags=re.IGNORECASE,
        )
        text = re.sub(
            r"(-?\d+(?:\.\d+)?)\s*e\s*(?:plus|\+)?\s*(\d+)",
            r"\1e+\2",
            text,
            flags=re.IGNORECASE,
        )
        return text

    def extract_spans(self, text: str) -> list[BaseSpan]:
        """Extract data science statistical, hyperparameter, and acronym spans."""
        if not text:
            return []

        blocked: list[tuple[int, int]] = []
        for neg_re in self._neg_res:
            for m in neg_re.finditer(text):
                blocked.append((m.start(), m.end()))

        occupied: list[tuple[int, int]] = []
        spans: list[BaseSpan] = []

        def _accept(span: BaseSpan) -> None:
            if _overlaps(span.start, span.end, blocked) or _overlaps(
                span.start, span.end, occupied
            ):
                return
            occupied.append((span.start, span.end))
            spans.append(span)

        for m in self._ci_re.finditer(text):
            _accept(StatMetricSpan(start=m.start(), end=m.end(), rendered=f"{m.group(1)}% CI"))

        for m in self._p_val_re.finditer(text):
            op = self._resolve_cmp(m.group(1), default="=")
            _accept(StatMetricSpan(start=m.start(), end=m.end(), rendered=f"p {op} {m.group(2)}"))

        for m in self._r2_re.finditer(text):
            op = self._resolve_cmp(m.group(1), default="=")
            _accept(StatMetricSpan(start=m.start(), end=m.end(), rendered=f"R² {op} {m.group(2)}"))

        for m in self._f1_re.finditer(text):
            op = self._resolve_cmp(m.group(1), default="=")
            _accept(StatMetricSpan(start=m.start(), end=m.end(), rendered=f"F1 {op} {m.group(2)}"))

        for m in self._eval_metric_re.finditer(text):
            metric_key = re.sub(r"[\s-]+", " ", m.group(1).strip().lower())
            canonical = _CANONICAL_ML_ACRONYMS.get(metric_key, m.group(1).upper())
            op = self._resolve_cmp(m.group(2), default="=")
            _accept(
                StatMetricSpan(
                    start=m.start(), end=m.end(), rendered=f"{canonical} {op} {m.group(3)}"
                )
            )

        for m in self._chi2_re.finditer(text):
            _accept(StatMetricSpan(start=m.start(), end=m.end(), rendered="χ²"))

        for m in self._z_score_re.finditer(text):
            _accept(StatMetricSpan(start=m.start(), end=m.end(), rendered="z-score"))

        for m in self._hp_re.finditer(text):
            key = re.sub(r"\s+", " ", m.group(1).strip().lower())
            canonical_hp = self.config.hyperparam_map.get(key)
            if canonical_hp is not None:
                _accept(
                    HyperparamSpan(
                        start=m.start(), end=m.end(), rendered=f"{canonical_hp}={m.group(2)}"
                    )
                )

        for m in self._topk_re.finditer(text):
            kind_letter = m.group(1).lower()
            val = m.group(2)
            rendered = f"top-{kind_letter}={val}" if val else f"top-{kind_letter}"
            _accept(HyperparamSpan(start=m.start(), end=m.end(), rendered=rendered))

        pending_context_acronyms: list[MlAcronymSpan] = []
        has_context = bool(spans) or bool(_ML_CONTEXT_CUES_RE.search(text))
        for m in self._acronym_re.finditer(text):
            key = m.group(1).lower()
            canonical_acr = self._acronyms.get(key)
            if canonical_acr is not None and m.group(0) != canonical_acr:
                span = MlAcronymSpan(start=m.start(), end=m.end(), acronym=canonical_acr)
                if key in _CONTEXT_DEPENDENT_ACRONYMS:
                    pending_context_acronyms.append(span)
                else:
                    has_context = True
                    _accept(span)

        if has_context:
            for span in pending_context_acronyms:
                _accept(span)

        spans.sort(key=lambda s: s.start)
        return spans
