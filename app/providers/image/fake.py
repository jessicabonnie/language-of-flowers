"""Placeholder image generator for development on machines without image generation (the Intel
Mac) and for tests. Draws a deterministic 'bouquet' of coloured circles plus the prompt text,
and reports progress like a real model would."""
import random
import textwrap
import time
from pathlib import Path

from PIL import Image, ImageDraw

from app.providers.image.base import ImageRequest, ImageResult, Progress

PALETTE = [(176, 48, 72), (235, 200, 210), (250, 245, 235), (120, 70, 150), (240, 190, 60), (200, 90, 40)]


class FakeImageGenerator:
    name = "fake"

    def __init__(self, step_delay: float = 0.0, steps: int = 8):
        self.step_delay, self.steps = step_delay, steps

    def generate(self, req: ImageRequest, out_path: Path, on_progress=None) -> ImageResult:
        t0 = time.time()
        total = req.steps or self.steps
        for step in range(1, total + 1):
            if self.step_delay:
                time.sleep(self.step_delay)
            if on_progress:
                on_progress(Progress(step, total))
        rng = random.Random(f"{req.prompt}|{req.seed}")
        w, h = req.width, req.height
        img = Image.new("RGB", (w, h), (244, 238, 226))
        d = ImageDraw.Draw(img)
        cx, cy = w / 2, h * 0.42
        d.polygon([(cx - w * 0.06, h * 0.55), (cx + w * 0.06, h * 0.55), (cx + w * 0.02, h * 0.95),
                   (cx - w * 0.02, h * 0.95)], fill=(90, 120, 70))
        for _ in range(28):
            r = rng.uniform(0.04, 0.09) * w
            x, y = cx + rng.gauss(0, w * 0.12), cy + rng.gauss(0, h * 0.09)
            d.ellipse([x - r, y - r, x + r, y + r], fill=rng.choice(PALETTE), outline=(60, 50, 40))
        d.text((w * 0.05, h * 0.02), "\n".join(textwrap.wrap(f"[placeholder] {req.prompt}", 90)[:4]),
               fill=(60, 50, 40))
        out_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(out_path)
        return ImageResult(path=out_path, model="fake", seed=req.seed, seconds=round(time.time() - t0, 3),
                           meta={"steps": total})
