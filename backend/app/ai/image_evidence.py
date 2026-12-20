"""Bounded local PNG evidence for an explicitly authorized quality review."""
from dataclasses import dataclass, field
from hashlib import sha256
from io import BytesIO

from PIL import Image

# Deliberately generous allowance for one <=768x432 image at high detail.
# Revisit against provider image accounting before changing dimensions/model.
IMAGE_INPUT_ALLOWANCE = 8192


@dataclass(frozen=True)
class ImageEvidence:
    png: bytes = field(repr=False)

    def __post_init__(self):
        if not isinstance(self.png, bytes) or not 0 < len(self.png) <= 2_000_000:
            raise ValueError("Invalid evidence size")
        try:
            with Image.open(BytesIO(self.png)) as image:
                if (image.format != "PNG" or image.mode != "RGB" or image.info
                        or not 0 < image.width <= 768 or not 0 < image.height <= 432):
                    raise ValueError("Invalid evidence image")
                image.load()
        except (OSError, SyntaxError) as exc:
            raise ValueError("Invalid evidence image") from exc

    @property
    def digest(self):
        return sha256(self.png).hexdigest()
