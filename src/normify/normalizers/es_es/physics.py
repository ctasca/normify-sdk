"""Spanish (es) physics normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._physics_base import BasePhysicsNormalizer, PhysicsLocaleConfig
from normify.normalizers.en_us.physics import _SHARED_PREFIXES

CONFIG = PhysicsLocaleConfig(
    locale="es-ES",
    compound_units={
        "metros por segundo al cuadrado": "m/s^2",
        "metro por segundo al cuadrado": "m/s^2",
        "newtons por metro cuadrado": "N/m^2",
        "julios por kilogramo kelvin": "J/(kg·K)",
        "vatios por metro kelvin": "W/(m·K)",
        "kilogramo metros por segundo": "kg·m/s",
        "kilovatios hora": "kWh",
        "kilovatio hora": "kWh",
    },
    si_prefixes=_SHARED_PREFIXES,
    base_si_units={
        "electronvoltios": "eV",
        "electronvoltio": "eV",
        "culombios": "C",
        "culombio": "C",
        "tesla": "T",
        "segundos": "s",
        "segundo": "s",
        "hercios": "Hz",
        "hertz": "Hz",
        "vatios": "W",
        "vatio": "W",
        "voltios": "V",
        "voltio": "V",
        "ohmios": "Ω",
        "ohmio": "Ω",
        "julios": "J",
        "julio": "J",
        "newtons": "N",
        "newton": "N",
        "pascales": "Pa",
        "pascal": "Pa",
    },
    unit_aliases={
        "electronvoltios": "eV",
        "culombios": "C",
        "weber": "Wb",
        "ohmios": "Ω",
        "ohmio": "Ω",
        "hercios": "Hz",
        "hertz": "Hz",
        "tesla": "T",
        "julios": "J",
        "julio": "J",
        "newtons": "N",
        "newton": "N",
        "pascales": "Pa",
        "pascal": "Pa",
        "amperios": "A",
        "kelvin": "K",
    },
    constant_phrases={
        "velocidad de la luz": "c",
        "constante de planck": "h",
        "constante de boltzmann": "k_B",
        "número de avogadro": "N_A",
    },
    non_physics_contexts=(re.compile(r"\bnikola\s+tesla\b", re.IGNORECASE),),
)

_PHYSICS = BasePhysicsNormalizer(CONFIG)
normalizer = Normalizer("physics", _PHYSICS)
normalize = _PHYSICS.normalize
