import math
import random

# Typical base levels (mg/Nm3) and normal-operation noise for a foundry stack.
BASE = {"PM": 85.0, "SO2": 210.0, "NOx": 260.0}
NOISE = {"PM": 6.0, "SO2": 12.0, "NOx": 15.0}
PHI = 0.98  # 1-second autocorrelation, so values drift smoothly rather than jump


class PollutantModel:
    def __init__(self, name: str, seed: int | None = None):
        self.name = name
        self.rng = random.Random(seed)
        self.dev = 0.0
        self.spike_left = 0
        self.spike_mult = 1.0
        self.sigma_innov = NOISE[name] * math.sqrt(1 - PHI ** 2)

    def step(self, t_epoch: float) -> float:
        """Return one 1-second value at the given epoch time."""
        # Autocorrelated noise
        self.dev = PHI * self.dev + self.rng.gauss(0, self.sigma_innov)

        # Daily load cycle, +/-12%
        daily = 1 + 0.12 * math.sin(2 * math.pi * (t_epoch % 86400) / 86400)

        # Random upsets: about one every 6 hours, lasting 2 to 15 minutes
        if self.spike_left == 0 and self.rng.random() < 1 / 21600:
            self.spike_left = self.rng.randint(120, 900)
            self.spike_mult = self.rng.uniform(1.3, 2.2)

        mult = daily
        if self.spike_left > 0:
            mult *= self.spike_mult
            self.spike_left -= 1

        return max(0.0, BASE[self.name] * mult + self.dev)