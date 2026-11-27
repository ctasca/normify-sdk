"""Typed Pydantic span schemas and auto-registry for structured normalization."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SPAN_REGISTRY: dict[str, type[BaseSpan]] = {}


class BaseSpan(BaseModel):
    """Base span with validated character offsets and automatic ``kind`` registration."""

    model_config = ConfigDict(frozen=True)

    kind: str
    start: int = Field(ge=0)
    end: int = Field(ge=0)

    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs: Any) -> None:
        super().__pydantic_init_subclass__(**kwargs)
        kind_field = cls.model_fields.get("kind")
        if kind_field is not None and isinstance(kind_field.default, str) and kind_field.default:
            SPAN_REGISTRY[kind_field.default] = cls

    @model_validator(mode="after")
    def _validate_bounds(self) -> BaseSpan:
        if self.end < self.start:
            raise ValueError(f"Span end ({self.end}) must be >= start ({self.start}).")
        return self

    def format(self) -> str:
        """Render this span into its normalized string representation."""
        raise NotImplementedError(f"{type(self).__name__} must implement format().")


class RatioSpan(BaseSpan):
    """Structured ratio expression (e.g., ``20/20``)."""

    kind: Literal["ratio"] = "ratio"
    numerator: int
    denominator: int

    def format(self) -> str:
        """Render ratio as ``numerator/denominator``."""
        return f"{self.numerator}/{self.denominator}"


class DecimalSpan(BaseSpan):
    """Structured decimal expression (e.g., ``20.5`` or ``1.05``)."""

    kind: Literal["decimal"] = "decimal"
    whole: int
    fractional: str

    @field_validator("fractional")
    @classmethod
    def _validate_fractional(cls, value: str) -> str:
        if not value or not value.isdigit():
            raise ValueError(f"Invalid fractional digits {value!r}: must be non-empty digits.")
        return value

    def format(self) -> str:
        """Render decimal as ``whole.fractional``."""
        return f"{self.whole}.{self.fractional}"


class IntegerSpan(BaseSpan):
    """Structured integer expression (e.g., ``245``)."""

    kind: Literal["integer"] = "integer"
    value: int

    def format(self) -> str:
        """Render integer as decimal digits."""
        return str(self.value)


class SignedSpan(BaseSpan):
    """Structured signed expression (e.g., ``-20`` or ``+2.5``)."""

    kind: Literal["signed"] = "signed"
    sign: Literal["+", "-"]
    value: str = Field(min_length=1)

    def format(self) -> str:
        """Render signed expression as ``sign + value``."""
        return f"{self.sign}{self.value}"


class PercentSpan(BaseSpan):
    """Structured percentage expression (e.g., ``20%`` or ``2.5%``)."""

    kind: Literal["percent"] = "percent"
    value: str = Field(min_length=1)

    def format(self) -> str:
        """Render percentage as ``value%``."""
        return f"{self.value}%"


class ExponentSpan(BaseSpan):
    """Structured exponential/power expression (e.g., ``2^3`` or ``10^-2``)."""

    kind: Literal["exponent"] = "exponent"
    base: str = Field(min_length=1)
    exponent: str = Field(min_length=1)

    def format(self) -> str:
        """Render exponential as ``base^exponent``."""
        return f"{self.base}^{self.exponent}"


MathSpan = Annotated[
    RatioSpan | DecimalSpan | IntegerSpan | SignedSpan | PercentSpan | ExponentSpan,
    Field(discriminator="kind"),
]

NormalizedSpan = BaseSpan


def parse_span(payload: dict[str, Any]) -> BaseSpan:
    """Deserialize a span dictionary using ``SPAN_REGISTRY`` keyed by ``kind``."""
    kind = payload.get("kind")
    if not isinstance(kind, str) or kind not in SPAN_REGISTRY:
        raise ValueError(f"Unknown span kind: {kind!r}.")
    return SPAN_REGISTRY[kind].model_validate(payload)
