# import math
# import random

# STATIONS = ["Station 1", "Station 2", "Station 3", "Station 4", "Station 5"]
# IST_OFFSET_S = 5.5 * 3600
# PHI = 0.98  # 1-second autocorrelation

# # base level, daily swing, peak hour (IST), noise (relative), unit
# PROFILE = {
#     "PM2.5": dict(base=45.0, swing=0.25, peak=9,  noise=0.15, unit="µg/m³"),
#     "PM10":  dict(base=95.0, swing=0.25, peak=9,  noise=0.15, unit="µg/m³"),
#     "SO2":   dict(base=28.0, swing=0.15, peak=10, noise=0.20, unit="µg/m³"),
#     "NO2":   dict(base=38.0, swing=0.30, peak=8,  noise=0.15, unit="µg/m³"),
#     "O3":    dict(base=55.0, swing=0.40, peak=15, noise=0.10, unit="µg/m³"),
#     "CO":    dict(base=1.0,  swing=0.30, peak=8,  noise=0.20, unit="mg/m³"),
#     "NH3":   dict(base=25.0, swing=0.10, peak=12, noise=0.20, unit="µg/m³"),
# }
# POLLUTANTS = list(PROFILE.keys())
# UNITS = {p: v["unit"] for p, v in PROFILE.items()}


# class AmbientModel:
#     """One 1-second signal for one station and one pollutant."""

#     def __init__(self, station: str, pollutant: str, seed: int):
#         self.p = PROFILE[pollutant]
#         self.rng = random.Random(seed)
#         self.level = self.p["base"] * self.rng.uniform(0.70, 1.35)  # station-specific level
#         self.dev = 0.0
#         self.sigma = self.p["noise"] * math.sqrt(1 - PHI ** 2)
#         self.event_left = 0
#         self.event_mult = 1.0

#     def step(self, t_epoch: float) -> float:
#         self.dev = PHI * self.dev + self.rng.gauss(0, self.sigma)

#         # Daily cycle in IST
#         h = ((t_epoch + IST_OFFSET_S) % 86400) / 3600
#         daily = 1 + self.p["swing"] * math.cos(2 * math.pi * (h - self.p["peak"]) / 24)

#         # Occasional pollution episodes: about one every 12 hours, lasting 10 to 40 minutes
#         if self.event_left == 0 and self.rng.random() < 1 / 43200:
#             self.event_left = self.rng.randint(600, 2400)
#             self.event_mult = self.rng.uniform(1.5, 2.5)
#         mult = 1.0
#         if self.event_left > 0:
#             mult = self.event_mult
#             self.event_left -= 1

#         return max(0.0, self.level * daily * mult * (1 + self.dev))

import math
import random

STATIONS = ["Station 1", "Station 2", "Station 3", "Station 4", "Station 5"]
IST_OFFSET_S = 5.5 * 3600
PHI = 0.98  # 1-second autocorrelation

# Simulated base level, daily swing, peak hour (IST), noise (relative), unit.
# Levels are typical urban values, set below the NAAQS limits. They are simulated, not measured.
PROFILE = {
    "PM2.5":   dict(base=45.0,  swing=0.25, peak=9,  noise=0.15, unit="µg/m³"),
    "PM10":    dict(base=95.0,  swing=0.25, peak=9,  noise=0.15, unit="µg/m³"),
    "SO2":     dict(base=28.0,  swing=0.15, peak=10, noise=0.20, unit="µg/m³"),
    "NO2":     dict(base=38.0,  swing=0.30, peak=8,  noise=0.15, unit="µg/m³"),
    "O3":      dict(base=55.0,  swing=0.40, peak=15, noise=0.10, unit="µg/m³"),
    "CO":      dict(base=1.0,   swing=0.30, peak=8,  noise=0.20, unit="mg/m³"),
    "NH3":     dict(base=25.0,  swing=0.10, peak=12, noise=0.20, unit="µg/m³"),
    "Pb":      dict(base=0.12,  swing=0.20, peak=9,  noise=0.25, unit="µg/m³"),
    "Benzene": dict(base=3.0,   swing=0.25, peak=8,  noise=0.20, unit="µg/m³"),
    "BaP":     dict(base=0.40,  swing=0.20, peak=20, noise=0.30, unit="ng/m³"),
    "As":      dict(base=2.0,   swing=0.15, peak=9,  noise=0.25, unit="ng/m³"),
    "Ni":      dict(base=10.0,  swing=0.15, peak=9,  noise=0.25, unit="ng/m³"),
}
POLLUTANTS = list(PROFILE.keys())
UNITS = {p: v["unit"] for p, v in PROFILE.items()}


class AmbientModel:
    """One 1-second signal for one station and one pollutant."""

    def __init__(self, station: str, pollutant: str, seed: int):
        self.p = PROFILE[pollutant]
        self.rng = random.Random(seed)
        self.level = self.p["base"] * self.rng.uniform(0.70, 1.35)  # station-specific level
        self.dev = 0.0
        self.sigma = self.p["noise"] * math.sqrt(1 - PHI ** 2)
        self.event_left = 0
        self.event_mult = 1.0

    def step(self, t_epoch: float) -> float:
        self.dev = PHI * self.dev + self.rng.gauss(0, self.sigma)

        # Daily cycle in IST
        h = ((t_epoch + IST_OFFSET_S) % 86400) / 3600
        daily = 1 + self.p["swing"] * math.cos(2 * math.pi * (h - self.p["peak"]) / 24)

        # Occasional pollution episodes: about one every 12 hours, lasting 10 to 40 minutes
        if self.event_left == 0 and self.rng.random() < 1 / 43200:
            self.event_left = self.rng.randint(600, 2400)
            self.event_mult = self.rng.uniform(1.5, 2.5)
        mult = 1.0
        if self.event_left > 0:
            mult = self.event_mult
            self.event_left -= 1

        return max(0.0, self.level * daily * mult * (1 + self.dev))