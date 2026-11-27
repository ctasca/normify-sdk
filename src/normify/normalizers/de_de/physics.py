"""German (de) physics normalizer."""

import re

from normify.normalizer import Normalizer
from normify.normalizers._physics_base import BasePhysicsNormalizer, PhysicsLocaleConfig
from normify.normalizers.en_us.physics import _SHARED_PREFIXES

CONFIG = PhysicsLocaleConfig(
    locale="de-DE",
    compound_units={
        "Meter pro Sekunde Quadrat": "m/s^2",
        "Meter pro Quadratsekunde": "m/s^2",
        "Newton pro Quadratmeter": "N/m^2",
        "Joule pro Kilogramm Kelvin": "J/(kg·K)",
        "Watt pro Meter Kelvin": "W/(m·K)",
        "Kilogramm Meter pro Sekunde": "kg·m/s",
        "Kilowattstunden": "kWh",
        "Kilowattstunde": "kWh",
    },
    si_prefixes={**_SHARED_PREFIXES, "mikro": "µ"},
    base_si_units={
        "Elektronenvolt": "eV",
        "Coulomb": "C",
        "Tesla": "T",
        "Sekunden": "s",
        "Sekunde": "s",
        "Hertz": "Hz",
        "Watt": "W",
        "Volt": "V",
        "Ohm": "Ω",
        "Joule": "J",
        "Newton": "N",
        "Pascal": "Pa",
    },
    unit_aliases={
        "Elektronenvolt": "eV",
        "Coulomb": "C",
        "Weber": "Wb",
        "Ohm": "Ω",
        "Hertz": "Hz",
        "Tesla": "T",
        "Joule": "J",
        "Newton": "N",
        "Pascal": "Pa",
        "Ampere": "A",
        "Kelvin": "K",
    },
    constant_phrases={
        "Lichtgeschwindigkeit": "c",
        "Plancksches Wirkungsquantum": "h",
        "Boltzmann-Konstante": "k_B",
        "Avogadro-Konstante": "N_A",
    },
    non_physics_contexts=(re.compile(r"\bnikola\s+tesla\b", re.IGNORECASE),),
)

_PHYSICS = BasePhysicsNormalizer(CONFIG)
normalizer = Normalizer("physics", _PHYSICS)
normalize = _PHYSICS.normalize
