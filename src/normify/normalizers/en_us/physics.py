"""English (en) physics normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._physics_base import BasePhysicsNormalizer, PhysicsLocaleConfig

_SHARED_PREFIXES = {
    "femto": "f",
    "pico": "p",
    "nano": "n",
    "micro": "µ",
    "milli": "m",
    "kilo": "k",
    "mega": "M",
    "giga": "G",
    "tera": "T",
}

CONFIG = PhysicsLocaleConfig(
    locale="en-US",
    compound_units={
        "meters per second squared": "m/s^2",
        "meter per second squared": "m/s^2",
        "newtons per square meter": "N/m^2",
        "newton per square meter": "N/m^2",
        "joules per kilogram kelvin": "J/(kg·K)",
        "watts per meter kelvin": "W/(m·K)",
        "kilogram meters per second": "kg·m/s",
        "kilowatt hours": "kWh",
        "kilowatt hour": "kWh",
        "watt hours": "Wh",
        "watt hour": "Wh",
    },
    si_prefixes=_SHARED_PREFIXES,
    base_si_units={
        "electronvolts": "eV",
        "electronvolt": "eV",
        "coulombs": "C",
        "coulomb": "C",
        "tesla": "T",
        "seconds": "s",
        "second": "s",
        "hertz": "Hz",
        "watts": "W",
        "watt": "W",
        "volts": "V",
        "volt": "V",
        "ohms": "Ω",
        "ohm": "Ω",
        "joules": "J",
        "joule": "J",
        "newtons": "N",
        "newton": "N",
        "pascals": "Pa",
        "pascal": "Pa",
    },
    unit_aliases={
        "electronvolts": "eV",
        "electronvolt": "eV",
        "coulombs": "C",
        "coulomb": "C",
        "webers": "Wb",
        "weber": "Wb",
        "ohms": "Ω",
        "ohm": "Ω",
        "hertz": "Hz",
        "tesla": "T",
        "joules": "J",
        "joule": "J",
        "newtons": "N",
        "newton": "N",
        "pascals": "Pa",
        "pascal": "Pa",
        "amperes": "A",
        "ampere": "A",
        "kelvin": "K",
    },
    constant_phrases={
        "speed of light": "c",
        "planck's constant": "h",
        "planck constant": "h",
        "boltzmann constant": "k_B",
        "avogadro's number": "N_A",
        "avogadro constant": "N_A",
    },
    non_physics_contexts=(
        re.compile(r"\bnikola\s+tesla\b", re.IGNORECASE),
        re.compile(r"\btesla\s+(?:model|car|stock|shares)\b", re.IGNORECASE),
        re.compile(r"\bwatt\s+a\s+surprise\b", re.IGNORECASE),
        re.compile(r"\bsecond\s+(?:place|chance|thought|time)\b", re.IGNORECASE),
        re.compile(r"\bisaac\s+newton\b", re.IGNORECASE),
    ),
)

_PHYSICS = BasePhysicsNormalizer(CONFIG)
normalizer = Normalizer("physics", _PHYSICS)
normalize = _PHYSICS.normalize
