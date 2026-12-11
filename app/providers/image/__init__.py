"""Image generation providers."""
from app.config import Settings


def make_image_generator(settings: Settings):
    if settings.image_generator == "fake":
        from app.providers.image.fake import FakeImageGenerator
        return FakeImageGenerator()
    raise NotImplementedError(
        f"image generator {settings.image_generator!r}: the mflux adapter is milestone M4 "
        "(Apple Silicon); see research/m0-image-benchmark.md")
