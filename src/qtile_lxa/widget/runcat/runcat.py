import shutil
import subprocess
from typing import Any

import psutil
from libqtile.log_utils import logger
from qtile_extras.widget import AnimatedImage

from .typing import RunCatConfig


class RunCat(AnimatedImage):
    def __init__(
        self,
        config: RunCatConfig | None = None,
        **kwargs: Any,
    ):
        self.config = config or RunCatConfig()

        self._resource_timer_started = False
        self._animation_started = False

        kwargs.setdefault(
            "filenames",
            [str(path) for path in self.config.filenames],
        )
        kwargs.setdefault("loop_count", self.config.loop_count)
        kwargs.setdefault("frame_interval", self.config.frame_interval)
        kwargs.setdefault("scale", self.config.scale)
        kwargs.setdefault("margin", self.config.margin)

        super().__init__(**kwargs)

    def log_errors(self, msg: str):
        if self.config.enable_logger:
            logger.error(msg)

    def _configure(self, qtile, bar):
        super()._configure(qtile, bar)

        if not self._animation_started:
            self._animation_started = True

            if self.config.resource == "cpu":
                psutil.cpu_percent(interval=None)

            self.animate()

        if not self._resource_timer_started:
            self._resource_timer_started = True

            self.timeout_add(
                self.config.poll_interval,
                self.update_resource,
            )

    def _queue_next(self):
        """Schedule the next frame using the current resource interval."""
        if self._do_loop and self.images:
            self._timer = self.timeout_add(
                max(0.01, self.frame_interval),
                self._next_frame,
            )

    def _next_frame(self):
        """Advance safely and wrap around the image sequence."""
        if not self.images:
            return

        self.index = (self.index + 1) % len(self.images)
        self.draw()

    def get_cpu_temperature(self) -> float | None:
        """Return CPU temperature in Celsius."""
        try:
            sensors = psutil.sensors_temperatures()

            # AMD k10temp
            for name, entries in sensors.items():
                if "k10temp" in name.lower():
                    for entry in entries:
                        label = (entry.label or "").lower()

                        if label in ("tdie", "tctl"):
                            return entry.current

            # Intel / other sensors
            for name, entries in sensors.items():
                if any(word in name.lower() for word in ("coretemp", "cpu")):
                    for entry in entries:
                        label = (entry.label or "").lower()

                        if "package" in label or "cpu" in label:
                            return entry.current

        except (AttributeError, OSError) as e:
            self.log_errors(f"CPU temperature read failed: {e}")

        return None

    def get_gpu_metrics(self) -> tuple[float | None, float | None]:
        """Return NVIDIA GPU utilization and temperature."""
        if not shutil.which("nvidia-smi"):
            return None, None

        try:
            result = subprocess.run(
                [
                    "nvidia-smi",
                    "--query-gpu=utilization.gpu,temperature.gpu",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=1.0,
                check=True,
            )

            values = result.stdout.strip().split(",")

            if len(values) >= 2:
                return (
                    float(values[0].strip()),
                    float(values[1].strip()),
                )

        except (subprocess.SubprocessError, ValueError, OSError) as e:
            self.log_errors(f"GPU metrics read failed: {e}")

        return None, None

    def get_resource_value(self) -> float | None:
        """Read the selected resource."""
        resource = self.config.resource

        if resource == "cpu":
            return psutil.cpu_percent(interval=None)

        if resource == "cpu_temp":
            return self.get_cpu_temperature()

        if resource == "ram":
            return psutil.virtual_memory().percent

        if resource in ("gpu", "gpu_temp"):
            gpu_load, gpu_temp = self.get_gpu_metrics()

            if resource == "gpu":
                return gpu_load

            return gpu_temp

        return None

    def update_resource(self):
        value = self.get_resource_value()

        if value is not None:
            config = self.config

            value_range = config.resource_max - config.resource_min

            if value_range > 0:
                ratio = (value - config.resource_min) / value_range
            else:
                ratio = 0.0

            ratio = max(0.0, min(ratio, 1.0))
            ratio = ratio**0.8

            interval = config.idle_interval - ratio * (
                config.idle_interval - config.busy_interval
            )

            self.frame_interval = max(
                config.busy_interval,
                min(interval, config.idle_interval),
            )

            if config.enable_logger:
                logger.debug(
                    "RunCat %s: %.1f | ratio %.2f | interval %.3fs",
                    config.resource,
                    value,
                    ratio,
                    self.frame_interval,
                )

        self.timeout_add(
            self.config.poll_interval,
            self.update_resource,
        )
