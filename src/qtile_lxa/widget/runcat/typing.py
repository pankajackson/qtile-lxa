from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from qtile_lxa import __ASSETS_DIR__

RunCatResource = Literal[
    "cpu",
    "cpu_temp",
    "gpu",
    "gpu_temp",
    "ram",
]


RUN_CAT_IMAGES_DIR = __ASSETS_DIR__ / "runcat/images/cat"

DEFAULT_RUN_CAT_IMAGES = [RUN_CAT_IMAGES_DIR / f"frame_{i:02d}.png" for i in range(6)]


@dataclass
class RunCatConfig:
    resource: RunCatResource = "cpu"

    filenames: list[Path] = field(default_factory=lambda: DEFAULT_RUN_CAT_IMAGES.copy())

    loop_count: int = 0
    frame_interval: float = 0.18
    scale: bool = True
    margin: int = 2

    poll_interval: float = 1.0
    idle_interval: float = 0.18
    busy_interval: float = 0.035

    resource_min: float = 0.0
    resource_max: float = 100.0

    enable_logger: bool = False
