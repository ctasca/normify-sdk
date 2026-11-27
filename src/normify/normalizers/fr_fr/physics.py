"""French (fr) physics normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._physics_base import BasePhysicsNormalizer, PhysicsLocaleConfig
from normify.normalizers.en_us.physics import _SHARED_PREFIXES

CONFIG = PhysicsLocaleConfig(
    locale="fr-FR",
    compound_units={
        "mètres par seconde carrée": "m/s^2",
        "mètre par seconde carrée": "m/s^2",
        "newtons par mètre carré": "N/m^2",
        "joules par kilogramme kelvin": "J/(kg·K)",
        "watts par mètre kelvin": "W/(m·K)",
        "kilogramme mètres par seconde": "kg·m/s",
        "kilowattheures": "kWh",
        "kilowattheure": "kWh",
    },
    si_prefixes=_SHARED_PREFIXES,
    base_si_units={
        "électronvolts": "eV",
        "électronvolt": "eV",
        "coulombs": "C",
        "coulomb": "C",
        "tesla": "T",
        "secondes": "s",
        "seconde": "s",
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
        "électronvolts": "eV",
        "électronvolt": "eV",
        "coulombs": "C",
        "coulomb": "C",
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
        "ampères": "A",
        "ampère": "A",
        "kelvin": "K",
    },
    constant_phrases={
        "vitesse de la lumière": "c",
        "constante de planck": "h",
        "constante de boltzmann": "k_B",
        "nombre d'avogadro": "N_A",
    },
    non_physics_contexts=(re.compile(r"\bnikola\s+tesla\b", re.IGNORECASE),),
)

_PHYSICS = BasePhysicsNormalizer(CONFIG)
normalizer = Normalizer("physics", _PHYSICS)
normalize = _PHYSICS.normalize
