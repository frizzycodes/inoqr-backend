import asyncio
import logging
import re
from uuid import uuid4

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from app.config import config

logger = logging.getLogger(__name__)

LOGO_FILENAME_RE = re.compile(r"^[a-f0-9]{32}\.(png|jpg|webp)$")
_LOGO_URL_PREFIX = "/api/v1/qrs/logo/"
_EXT_TO_CONTENT_TYPE = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "webp": "image/webp",
}

_s3_client = None
_bucket_ready = False


def _get_client():
    global _s3_client
    if _s3_client is None:
        _s3_client = boto3.client(
            "s3",
            endpoint_url=config.S3_ENDPOINT_URL,
            aws_access_key_id=config.S3_ACCESS_KEY,
            aws_secret_access_key=config.S3_SECRET_KEY,
            region_name=config.S3_REGION,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
            ),
        )
    return _s3_client


def _ensure_bucket_sync() -> None:
    global _bucket_ready
    if _bucket_ready:
        return
    client = _get_client()
    try:
        client.head_bucket(Bucket=config.S3_BUCKET)
    except ClientError as exc:
        code = str(exc.response.get("Error", {}).get("Code", ""))
        if code in ("404", "NoSuchBucket", "NotFound"):
            client.create_bucket(Bucket=config.S3_BUCKET)
        else:
            raise
    _bucket_ready = True


def _upload_logo_sync(data: bytes, ext: str, content_type: str) -> str:
    _ensure_bucket_sync()
    key = f"{uuid4().hex}.{ext}"
    _get_client().put_object(
        Bucket=config.S3_BUCKET,
        Key=key,
        Body=data,
        ContentType=content_type,
        CacheControl="public, max-age=31536000, immutable",
    )
    return f"{config.API_BASE_URL.rstrip('/')}{_LOGO_URL_PREFIX}{key}"


def _get_logo_sync(filename: str) -> tuple[bytes, str] | None:
    if not LOGO_FILENAME_RE.fullmatch(filename):
        return None
    try:
        obj = _get_client().get_object(Bucket=config.S3_BUCKET, Key=filename)
        body = obj["Body"].read()
        ext = filename.rsplit(".", 1)[1]
        content_type = _EXT_TO_CONTENT_TYPE[ext]
        return body, content_type
    except ClientError as exc:
        code = str(exc.response.get("Error", {}).get("Code", ""))
        if code in ("404", "NoSuchKey", "NoSuchBucket", "NotFound"):
            return None
        raise


def _extract_logo_key(url: str | None) -> str | None:
    if not url or _LOGO_URL_PREFIX not in url:
        return None
    filename = url.rsplit(_LOGO_URL_PREFIX, 1)[-1].split("?", 1)[0]
    if LOGO_FILENAME_RE.fullmatch(filename):
        return filename
    return None


def _delete_logo_sync(filename: str) -> None:
    try:
        _get_client().delete_object(Bucket=config.S3_BUCKET, Key=filename)
    except Exception:
        logger.warning("Failed to delete logo object %s from storage", filename, exc_info=True)


async def upload_logo(data: bytes, ext: str, content_type: str) -> str:
    return await asyncio.to_thread(_upload_logo_sync, data, ext, content_type)


async def get_logo(filename: str) -> tuple[bytes, str] | None:
    return await asyncio.to_thread(_get_logo_sync, filename)


async def delete_logo_by_url(url: str | None) -> None:
    filename = _extract_logo_key(url)
    if filename is None:
        return
    await asyncio.to_thread(_delete_logo_sync, filename)
