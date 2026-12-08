import shutil
import subprocess

import psutil
from libqtile.log_utils import logger
from qtile_extras.widget import AnimatedImage
from qtile_lxa import __ASSETS_DIR__


class RunCat(AnimatedImage):
    defaults = [
        ("resource", "cpu", "Resource controlling animation speed"),
        ("poll_interval", 1.0, "Resource polling interval"),
        ("idle_interval", 0.18, "Frame interval at minimum utilization"),
        ("busy_interval", 0.035, "Frame interval at maximum utilization"),
        ("resource_min", 0.0, "Resource value mapped to idle speed"),
        ("resource_max", 100.0, "Resource value mapped to maximum speed"),
        (
            "filenames",
            [
                "/home/jackson/Documents/runcat_assets/frame_00.png",
                "/home/jackson/Documents/runcat_assets/frame_01.png",
                "/home/jackson/Documents/runcat_assets/frame_02.png",
                "/home/jackson/Documents/runcat_assets/frame_03.png",
                "/home/jackson/Documents/runcat_assets/frame_04.png",
                "/home/jackson/Documents/runcat_assets/frame_05.png",
            ],
            "Cat Image frames",
        ),
    ]

    RESOURCES = {
        "cpu",
        "cpu_temp",
        "gpu",
        "gpu_temp",
        "ram",
    }

    def __init__(self, **config):
        super().__init__(**config)
        self.add_defaults(RunCat.defaults)

        if self.resource not in self.RESOURCES:
            raise ValueError(
                f"Invalid RunCat resource: {self.resource!r}. "
                f"Choose from: {', '.join(sorted(self.RESOURCES))}"
            )

        self._cpu_timer_started = False
        self._animation_started = False

    def _configure(self, qtile, bar):
        super()._configure(qtile, bar)

        if not self._animation_started:
            self._animation_started = True

            if self.resource == "cpu":
                psutil.cpu_percent(interval=None)

            self.animate()

        if not self._cpu_timer_started:
            self._cpu_timer_started = True
            self.timeout_add(self.poll_interval, self.update_resource)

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

    def get_cpu_temperature(self):
        """Return CPU temperature in Celsius, or None."""
        try:
            sensors = psutil.sensors_temperatures()

            for name, entries in sensors.items():
                if "k10temp" in name.lower():
                    for entry in entries:
                        label = (entry.label or "").lower()

                        if label in ("tdie", "tctl"):
                            return entry.current

            for name, entries in sensors.items():
                if any(word in name.lower() for word in ("coretemp", "cpu")):
                    for entry in entries:
                        label = (entry.label or "").lower()

                        if "package" in label or "cpu" in label:
                            return entry.current

        except (AttributeError, OSError):
            pass

        return None

    def get_gpu_metrics(self):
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
                gpu_load = float(values[0].strip())
                gpu_temp = float(values[1].strip())
                return gpu_load, gpu_temp

        except (subprocess.SubprocessError, ValueError, OSError):
            logger.debug("Unable to read NVIDIA GPU metrics", exc_info=True)

        return None, None

    def get_resource_value(self):
        """Return the selected resource's current value."""
        if self.resource == "cpu":
            return psutil.cpu_percent(interval=None)

        if self.resource == "cpu_temp":
            return self.get_cpu_temperature()

        if self.resource == "ram":
            return psutil.virtual_memory().percent

        if self.resource in ("gpu", "gpu_temp"):
            gpu_load, gpu_temp = self.get_gpu_metrics()

            if self.resource == "gpu":
                return gpu_load

            return gpu_temp

        return None

    def update_resource(self):
        value = self.get_resource_value()

        if value is not None:
            # Convert the selected resource value into a 0.0–1.0 ratio.
            value_range = self.resource_max - self.resource_min

            if value_range > 0:
                ratio = (value - self.resource_min) / value_range
            else:
                ratio = 0.0

            ratio = max(0.0, min(ratio, 1.0))
            ratio = ratio**0.8

            # Higher resource usage means faster animation.
            interval = self.idle_interval - ratio * (
                self.idle_interval - self.busy_interval
            )

            self.frame_interval = max(
                self.busy_interval,
                min(interval, self.idle_interval),
            )

            logger.debug(
                "RunCat %s: %.1f | ratio %.2f | interval %.3fs",
                self.resource,
                value,
                ratio,
                self.frame_interval,
            )

        else:
            logger.debug("RunCat: unable to read resource %s", self.resource)

        self.timeout_add(self.poll_interval, self.update_resource)


run_cat = RunCat(
    filenames=[
        "/home/jackson/Documents/runcat_assets/frame_00.png",
        "/home/jackson/Documents/runcat_assets/frame_01.png",
        "/home/jackson/Documents/runcat_assets/frame_02.png",
        "/home/jackson/Documents/runcat_assets/frame_03.png",
        "/home/jackson/Documents/runcat_assets/frame_04.png",
        "/home/jackson/Documents/runcat_assets/frame_05.png",
    ],
    resource="cpu_temp",
    resource_min=40,
    resource_max=85,
    loop_count=0,
    frame_interval=0.18,
    poll_interval=1.0,
    idle_interval=0.18,
    busy_interval=0.035,
    scale=True,
    margin=2,
)
