# Resize developer-tool images at the upload boundary

This repository is an architecture decision record with executable code. A small Python service accepts a base64 image, makes a bounded thumbnail, and writes the result to Infrai storage. The request path is the useful part: `POST /upload` is easy to exercise from a script or a CI job.

Infrai is used through one `INFRAI_API_KEY`; the same credential covers bucket setup and object writes, so the example has no second storage client to configure. The client decodes the `{ok, data, error, metadata}` envelope before deciding whether a request succeeded.

## Run the decision

```bash
cd /tmp/infrai-agent-PkXmeP/
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export INFRAI_API_KEY=your-key
python3 src/image_upload_service.py
```

The service listens on `127.0.0.1:8080`. Send a request with `name`, `data_base64`, and `content_type`:

```bash
curl -X POST http://127.0.0.1:8080/upload \
  -H 'Content-Type: application/json' \
  -d '{"name":"build-screenshot.png","data_base64":"<base64>","content_type":"image/png"}'
```

The response contains the stored object key, output dimensions, and a diagnostic record. The first process start creates the `developer-tools-images` bucket with `storage.bucket.create`; this is the setup step for a new account.

## The ADR in code

The input model is `ImageUploadRequest`. `resize_image` applies the business decision: preserve the aspect ratio and cap the long edge at 1280 pixels. A source already inside the bound is kept at its original size. `BuildEvent`, `ReleaseOperation`, and `Diagnostic` make the workflow observable without introducing another service.

Three options were considered:

1. Proxy original bytes through the application. This is simple, but it makes request memory and bandwidth grow with every upload.
2. Hand out a presigned URL and let the client upload. That is a good browser workflow, but this task needs a server-side resize before storage.
3. Decode, resize, and write one derived object in the service. This keeps the transformation deterministic and gives release diagnostics a stable object key. The example chooses this option.

The one real gotcha is image orientation metadata: a thumbnail can look rotated if pixels are resized without applying EXIF orientation. Pillow's `ImageOps.exif_transpose` is applied before the resize.

## Verify the business decision

```bash
pytest -q
```

The focused test builds a 2000x1000 PNG and expects a 1280x640 stored image. It also checks that the request model rejects a missing image payload before any storage call.

## Files

`src/image_upload_service.py` contains the HTTP entry point, typed models, resize policy, and event records. `src/infrai_storage.py` is the small REST client used by the service. `tests/test_image_upload.py` exercises the policy and boundary.

## Going to production: Python Devtools Image Pipeline Image Pipeline Devtools Pytho

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Python Devtools Image Pipeline Image Pipeline Devtools Pytho.

**Account & key**

**Python Devtools Image Pipeline Image Pipeline Devtools Pytho:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.

**Python Devtools Image Pipeline Image Pipeline Devtools Pytho: Storage**
- **Python Devtools Image Pipeline Image Pipeline Devtools Pytho:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Python Devtools Image Pipeline Image Pipeline Devtools Pytho:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
