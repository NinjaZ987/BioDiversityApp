import io
import uuid

import boto3
from PIL import Image, ImageOps

from app.config import settings

s3 = boto3.client(
    "s3",
    aws_access_key_id=settings.aws_access_key_id,
    aws_secret_access_key=settings.aws_secret_access_key,
    region_name=settings.aws_region,
)


def upload_observation_photo(file_bytes: bytes, project_id: int, obs_id: int) -> dict:
    photo_id = uuid.uuid4().hex
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(file_bytes))).convert("RGB")

    # 1. Compressed full-size WebP (max 1920px)
    full_img = img.copy()
    full_img.thumbnail((1920, 1920))
    full_buf = io.BytesIO()
    full_img.save(full_buf, format="WEBP", quality=82)
    full_buf.seek(0)

    # 2. Thumbnail WebP (max 300px)
    thumb_img = img.copy()
    thumb_img.thumbnail((300, 300))
    thumb_buf = io.BytesIO()
    thumb_img.save(thumb_buf, format="WEBP", quality=75)
    thumb_buf.seek(0)

    full_key = f"projects/{project_id}/observations/{obs_id}/{photo_id}.webp"
    thumb_key = f"projects/{project_id}/observations/{obs_id}/{photo_id}_thumb.webp"

    s3.put_object(
        Bucket=settings.s3_bucket,
        Key=full_key,
        Body=full_buf,
        ContentType="image/webp",
    )
    s3.put_object(
        Bucket=settings.s3_bucket,
        Key=thumb_key,
        Body=thumb_buf,
        ContentType="image/webp",
    )

    return {"key": full_key, "thumbnail_key": thumb_key}


def presigned_url(key: str, expires_in: int = 3600) -> str:
    return s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.s3_bucket, "Key": key},
        ExpiresIn=expires_in,
    )
