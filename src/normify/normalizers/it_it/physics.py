"""Italian (it) physics normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._physics_base import BasePhysicsNormalizer, PhysicsLocaleConfig
from normify.normalizers.en_us.physics import _SHARED_PREFIXES

CONFIG = PhysicsLocaleConfig(
    locale="it-IT",
    compound_units={
        "metri al secondo quadrato": "m/s^2",
        "metro al secondo quadrato": "m/s^2",
        "newton per metro quadrato": "N/m^2",
        "joule per chilogrammo kelvin": "J/(kg·K)",
        "watt per metro kelvin": "W/(m·K)",
        "chilogrammo metri al secondo": "kg·m/s",
        "chilowattora": "kWh",
        "kilowattora": "kWh",
    },
    si_prefixes={**_SHARED_PREFIXES, "chilo": "k"},
    base_si_units={
        "elettronvolt": "eV",
        "coulomb": "C",
        "tesla": "T",
        "secondi": "s",
        "secondo": "s",
        "hertz": "Hz",
        "watt": "W",
        "volt": "V",
        "ohm": "Ω",
        "joule": "J",
        "newton": "N",
        "pascal": "Pa",
    },
    unit_aliases={
        "elettronvolt": "eV",
        "coulomb": "C",
        "weber": "Wb",
        "ohm": "Ω",
        "hertz": "Hz",
        "tesla": "T",
        "joule": "J",
        "newton": "N",
        "pascal": "Pa",
        "ampere": "A",
        "kelvin": "K",
    },
    constant_phrases={
        "velocità della luce": "c",
        "costante di planck": "h",
        "costante di boltzmann": "k_B",
        "numero di avogadro": "N_A",
    },
    non_physics_contexts=(
        re.compile(r"\bnikola\s+tesla\b", re.IGNORECASE),
        re.compile(r"\bsecondo\s+(?:posto|me|noi|lui)\b", re.IGNORECASE),
    ),
)

_PHYSICS = BasePhysicsNormalizer(CONFIG)
normalizer = Normalizer("physics", _PHYSICS)
normalize = _PHYSICS.normalize
