import base64
import os
from pathlib import Path
import subprocess
import sys
from io import BytesIO

import pytest
from PIL import Image

from src.image_upload_service import ImageUploadRequest, resize_image


@pytest.mark.parametrize("as_script", [False, True])
def test_import_without_storage_credentials(as_script: bool) -> None:
    root = Path(__file__).resolve().parents[1]
    environment = os.environ.copy()
    environment.pop("INFRAI_API_KEY", None)
    code = (
        "import runpy, sys; sys.path.insert(0, 'src'); "
        "runpy.run_path('src/image_upload_service.py')"
        if as_script else "import src.image_upload_service"
    )
    subprocess.run([sys.executable, "-c", code], cwd=root, env=environment, check=True)


def encoded_png(width: int, height: int) -> str:
    image = Image.new("RGB", (width, height), "navy")
    output = BytesIO()
    image.save(output, format="PNG")
    return base64.b64encode(output.getvalue()).decode("ascii")


def test_resize_policy_caps_long_edge_and_preserves_ratio() -> None:
    resized, width, height = resize_image(base64.b64decode(encoded_png(2000, 1000)))
    assert (width, height) == (1280, 640)
    with Image.open(BytesIO(resized)) as image:
        assert image.size == (1280, 640)


def test_request_model_requires_payload() -> None:
    with pytest.raises(ValueError):
        ImageUploadRequest.from_dict({"name": "shot.png", "content_type": "image/png"})

