from __future__ import annotations

import base64
import json
from dataclasses import asdict, dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import BytesIO
from typing import Any
from uuid import uuid4

from PIL import Image, ImageOps

if __package__:
    from .infrai_storage import InfraiError, StorageClient
else:
    from infrai_storage import InfraiError, StorageClient

BUCKET = "developer-tools-images"
MAX_EDGE = 1280


@dataclass(frozen=True)
class ImageUploadRequest:
    name: str
    data_base64: str
    content_type: str

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "ImageUploadRequest":
        name, data, content_type = value.get("name"), value.get("data_base64"), value.get("content_type")
        if not all(isinstance(item, str) and item for item in (name, data, content_type)):
            raise ValueError("name, data_base64, and content_type are required")
        return cls(name=name, data_base64=data, content_type=content_type)


@dataclass(frozen=True)
class BuildEvent:
    event: str
    source_name: str
    output_key: str
    width: int
    height: int


@dataclass(frozen=True)
class ReleaseOperation:
    operation: str
    object_key: str
    status: str


@dataclass(frozen=True)
class Diagnostic:
    code: str
    message: str


def resize_image(raw: bytes) -> tuple[bytes, int, int]:
    with Image.open(BytesIO(raw)) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
        image.thumbnail((MAX_EDGE, MAX_EDGE), Image.Resampling.LANCZOS)
        output = BytesIO()
        image.save(output, format="PNG", optimize=True)
        return output.getvalue(), image.width, image.height


def handle_upload(request: ImageUploadRequest, storage: StorageClient) -> dict[str, Any]:
    resized, width, height = resize_image(base64.b64decode(request.data_base64))
    key = f"thumbnails/{uuid4().hex}-{request.name.rsplit('/', 1)[-1]}"
    stored = storage.put_object(BUCKET, key, base64.b64encode(resized).decode("ascii"), "image/png")
    event = BuildEvent("image.thumbnail.created", request.name, key, width, height)
    release = ReleaseOperation("store-thumbnail", key, "published")
    diagnostic = Diagnostic("thumbnail.persisted", "resized image stored")
    return {"object": stored, "event": asdict(event), "release": asdict(release), "diagnostic": asdict(diagnostic)}


class UploadHandler(BaseHTTPRequestHandler):
    storage: StorageClient

    def do_POST(self) -> None:
        if self.path != "/upload":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            request = ImageUploadRequest.from_dict(json.loads(self.rfile.read(length)))
            result = handle_upload(request, self.storage)
            body = json.dumps(result).encode("utf-8")
            self.send_response(201)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (ValueError, TypeError, json.JSONDecodeError) as error:
            self.send_error(400, str(error))
        except InfraiError as error:
            self.send_error(502, str(error))


def main() -> None:
    storage = StorageClient()
    storage.create_bucket(BUCKET)
    UploadHandler.storage = storage
    HTTPServer(("127.0.0.1", 8080), UploadHandler).serve_forever()


if __name__ == "__main__":
    main()

