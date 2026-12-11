from PIL import Image

from app.providers.image.base import ImageRequest
from app.providers.image.fake import FakeImageGenerator


def test_fake_generator_reports_progress_and_is_deterministic(tmp_path):
    seen = []
    gen = FakeImageGenerator(steps=4)
    req = ImageRequest(prompt="red roses and ivy", width=256, height=256, seed=7)
    r1 = gen.generate(req, tmp_path / "a.png", on_progress=seen.append)
    r2 = gen.generate(req, tmp_path / "b.png")
    assert [p.step for p in seen] == [1, 2, 3, 4] and seen[-1].total == 4
    assert Image.open(r1.path).size == (256, 256)
    assert r1.path.read_bytes() == r2.path.read_bytes()
