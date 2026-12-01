from collections import defaultdict
from datetime import datetime, timezone


class SixMinuteAggregator:
    """Groups 1-second samples into clock-aligned 6-minute buckets."""

    def __init__(self, window_s: int = 360):
        self.window_s = window_s
        self.bucket_key = None
        self.sums = defaultdict(float)
        self.count = 0

    def add(self, epoch: float, values: dict[str, float]):
        """Add one sample. Returns a list of (bucket_start_utc, averages) that just closed."""
        key = int(epoch // self.window_s)
        finished = []

        if self.bucket_key is not None and key != self.bucket_key and self.count:
            finished.append(self._flush())

        self.bucket_key = key
        for name, value in values.items():
            self.sums[name] += value
        self.count += 1
        return finished

    def _flush(self):
        bucket_start = datetime.fromtimestamp(self.bucket_key * self.window_s, tz=timezone.utc)
        averages = {k: v / self.count for k, v in self.sums.items()}
        self.sums.clear()
        self.count = 0
        return bucket_start, averages