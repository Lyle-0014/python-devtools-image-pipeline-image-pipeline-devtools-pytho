"""Small typed client for the storage capabilities used by the example."""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code, self.detail, self.status = code, detail, status


@dataclass
class StorageClient:
    base_url: str = "https://api.infrai.cc"
    api_key: str = ""
    attempts: int = 3

    def __post_init__(self) -> None:
        self.api_key = self.api_key or os.environ.get("INFRAI_API_KEY", "")
        if not self.api_key:
            raise ValueError("INFRAI_API_KEY is required")

    def _call(self, method: str, path: str, body: dict[str, Any]) -> Any:
        payload = json.dumps(body).encode("utf-8")
        for attempt in range(self.attempts):
            request = Request(
                self.base_url + path,
                data=payload,
                method=method,
                headers={"Authorization": "Bearer " + self.api_key, "Content-Type": "application/json"},
            )
            try:
                with urlopen(request, timeout=20) as response:
                    status, raw = response.status, response.read()
            except HTTPError as error:
                status, raw = error.code, error.read()
                if status == 429 and attempt + 1 < self.attempts:
                    delay = float(error.headers.get("Retry-After", 2 ** attempt))
                    time.sleep(delay)
                    continue
                if status >= 500 and attempt + 1 < self.attempts:
                    time.sleep(2 ** attempt)
                    continue
            except URLError:
                if attempt + 1 < self.attempts:
                    time.sleep(2 ** attempt)
                    continue
                raise
            envelope = json.loads(raw.decode("utf-8"))
            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, status)
            return envelope.get("data")
        raise RuntimeError("request attempts exhausted")

    def create_bucket(self, name: str) -> Any:
        return self._call("POST", "/v1/storage/bucket/create", {"name": name})

    def put_object(self, bucket: str, key: str, data_base64: str, content_type: str) -> Any:
        return self._call(
            "PUT",
            f"/v1/storage/object/put/{bucket}/{key}",
            {"data_base64": data_base64, "content_type": content_type},
        )

