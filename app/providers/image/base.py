"""ImageGenerator interface. The request is model-agnostic; each adapter maps it to its own
parameters. Implementations: fake (any Mac), mflux (Apple Silicon, M4); later ComfyUI/hosted."""
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class ImageRequest:
    prompt: str
    negative: str = ""
    width: int = 1024
    height: int = 1024
    seed: int = 0
    steps: int | None = None          # None = the model's default
    model: str | None = None          # logical model id, e.g. "z-image-turbo"; None = configured default
    quantize: int | None = 8          # 4 / 6 / 8 bits, or None for full precision
    loras: tuple[str, ...] = ()       # logical LoRA ids (M5)


@dataclass(frozen=True)
class Progress:
    step: int
    total: int


@dataclass
class ImageResult:
    path: Path
    model: str
    seed: int
    seconds: float
    meta: dict = field(default_factory=dict)


class ImageGenerator(Protocol):
    name: str

    def generate(self, req: ImageRequest, out_path: Path,
                 on_progress: Callable[[Progress], None] | None = None) -> ImageResult: ...
