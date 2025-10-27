from fastapi import UploadFile
from PIL import Image
import io
import boto3
import shortuuid
from typing import Union

from app.utils import errors as general_errors

from app.utils.config import config
from app.utils.logger import logger

r2_logger = logger.getChild("r2")

r2 = boto3.resource(
    "s3",
    endpoint_url=config.CLOUDFLARE_R2_ENDPOINT_URL,
    aws_access_key_id=config.CLOUDFLARE_R2_ACCESS_KEY_ID,
    aws_secret_access_key=config.CLOUDFLARE_R2_ACCESS_KEY_SECRET,
)


def convert_image_to_webp(file: Union[UploadFile, io.BytesIO, bytes, bytearray]):
    """將圖片轉換為 WebP 格式 (同步)。
    支援 UploadFile（使用 .file）、BytesIO、bytes/bytearray 與一般檔案物件。
    """
    try:
        if isinstance(file, UploadFile):
            image_file = file.file  # SpooledTemporaryFile, supports seek/tell
            try:
                image_file.seek(0)
            except Exception:
                pass
        elif isinstance(file, (bytes, bytearray)):
            image_file = io.BytesIO(file)
        elif isinstance(file, io.BytesIO):
            image_file = file
        elif hasattr(file, "file") and hasattr(file.file, "read"):
            # Prefer the underlying sync file if available (e.g., Starlette UploadFile)
            image_file = file.file
            try:
                image_file.seek(0)
            except Exception:
                pass
        elif hasattr(file, "read"):
            # Generic sync file-like
            image_file = file
            try:
                image_file.seek(0)
            except Exception:
                pass
        else:
            raise TypeError("Unsupported file-like object for image reading")

        image = Image.open(image_file)
        output = io.BytesIO()

        # resize image width to 3840 if it's too large
        if getattr(image, "width", None) and image.width > 3840:
            ratio = 3840 / image.width
            image = image.resize((3840, int(image.height * ratio)))

        image.save(output, format="WEBP")
        output.seek(0)
        return output

    except Exception as e:
        r2_logger.error(e)
        raise general_errors.ImageConvertError


def upload_to_r2(
    image_data: io.BytesIO, group_id: int, photo_id: str, tutor_avatar: bool = False
):
    """將圖片上傳到 S3 儲存（或兼容的對象存儲，如 Cloudflare R2）"""

    key = f"{group_id}/{photo_id}.webp"

    if tutor_avatar:
        key = f"tutor_avatars/{photo_id}.webp"

        try:
            r2.meta.client.upload_fileobj(
                image_data,
                config.CLOUDFLARE_R2_BUCKET_NAME,
                key,
                ExtraArgs={"Metadata": {"group": "tutor_avatars"}},
            )
            return key
        except Exception as e:
            r2_logger.error(e)
            raise general_errors.ImageUploadError

    try:
        r2.meta.client.upload_fileobj(
            image_data,
            config.CLOUDFLARE_R2_BUCKET_NAME,
            key,
            ExtraArgs={"Metadata": {"group": str(group_id)}},
        )
        return key

    except Exception as e:
        r2_logger.error(e)
        raise general_errors.ImageUploadError


def upload_thumbnail(file: UploadFile, content_id: int):
    """上傳縮略圖"""

    # # 確保文件類型是圖片類型
    # if not file.content_type.startswith("image/"):
    #     raise NotImageError

    # 圖片轉換為 WebP 格式
    image_raw_webp = convert_image_to_webp(file)

    key = f"content/{content_id}/thumbnail.webp"

    # 將圖片上傳到 S3
    try:
        r2.meta.client.upload_fileobj(
            image_raw_webp,
            config.CLOUDFLARE_R2_BUCKET_NAME,
            key,
            ExtraArgs={"Metadata": {"group": "thumbnail"}},
        )

    except Exception as e:
        r2_logger.error(e)
        raise general_errors.ImageUploadError

    uri = f"{config.CLOUDFLARE_R2_ACCESS_URL}/{config.CLOUDFLARE_R2_BUCKET_NAME}/{key}"

    # 返回圖片的 URL 信息
    image_data = {"content_id": content_id, "uri": uri}

    return image_data


def upload_photo_from_stream(image_stream: io.BytesIO, group_id: int):
    """
    Uploads a photo from a memory stream, converts to WebP, and stores in R2.
    """
    photo_id = str(shortuuid.uuid())

    # Convert the image stream (which could be any format) to WebP
    image_webp = convert_image_to_webp(image_stream)

    # Upload the WebP image to R2
    key = upload_to_r2(image_webp, group_id, photo_id)

    uri = f"{config.CLOUDFLARE_R2_ACCESS_URL}/{config.CLOUDFLARE_R2_BUCKET_NAME}/{key}"

    # Return the new image's ID and URI
    image_data = {"id": photo_id, "uri": uri}
    return image_data


def upload_banner(image_stream: io.BytesIO, key: str):
    """
    Uploads a banner from a memory stream to R2.
    The key should be the full path in the bucket, e.g., 'groups/123/banner.webp'.
    """
    try:
        # The image from GDrive might not be webp, so we convert it.
        webp_image_stream = convert_image_to_webp(image_stream)

        r2.meta.client.upload_fileobj(
            webp_image_stream,
            config.CLOUDFLARE_R2_BUCKET_NAME,
            key,
            ExtraArgs={"ContentType": "image/webp"},
        )

        uri = f"{config.CLOUDFLARE_R2_ACCESS_URL}/{config.CLOUDFLARE_R2_BUCKET_NAME}/{key}"
        return uri

    except Exception as e:
        r2_logger.error(f"Failed to upload banner with key {key}: {e}")
        raise general_errors.ImageUploadError


def upload_photo(
    file: UploadFile, group_id: int, tutor_avatar: bool = False, thumbnail: bool = False
):
    """處理圖片轉換與上傳"""
    photo_id = str(shortuuid.uuid())

    # 確保文件類型是圖片類型 (選擇性)
    if not file.content_type.startswith("image/"):
        raise general_errors.NotImageError

    # 圖片轉換為 WebP 格式
    image = convert_image_to_webp(file)

    # 將圖片上傳到 S3
    key = upload_to_r2(image, group_id, photo_id, tutor_avatar)

    uri = f"{config.CLOUDFLARE_R2_ACCESS_URL}/{config.CLOUDFLARE_R2_BUCKET_NAME}/{key}"

    # 返回圖片的 URL 信息
    image_data = {"id": photo_id, "uri": uri}

    return image_data


def delete_photo(photo_id: str, group_id: int):
    """刪除圖片"""
    key = f"{group_id}/{photo_id}.webp"

    try:
        r2.meta.client.delete_object(
            Bucket=config.CLOUDFLARE_R2_BUCKET_NAME,
            Key=key,
        )

    except Exception as e:
        r2_logger.error(e)
        raise general_errors.ImageDeleteError

    return True


def check_preview_gif_exists(video_id: str) -> bool:
    """檢查預覽 GIF 是否存在於 R2"""
    key = f"talks/thumbnails/{video_id}/preview.gif"
    
    try:
        r2.meta.client.head_object(
            Bucket=config.CLOUDFLARE_R2_BUCKET_NAME,
            Key=key
        )
        return True
    except Exception as e:
        # 如果物件不存在，會拋出 ClientError
        return False


def upload_preview_gif(video_id: str, gif_data: bytes) -> str:
    """上傳預覽 GIF 到 R2"""
    key = f"talks/thumbnails/{video_id}/preview.gif"
    
    try:
        gif_stream = io.BytesIO(gif_data)
        r2.meta.client.upload_fileobj(
            gif_stream,
            config.CLOUDFLARE_R2_BUCKET_NAME,
            key,
            ExtraArgs={
                "ContentType": "image/gif",
                "Metadata": {"type": "preview_gif"}
            }
        )
        
        uri = f"{config.CLOUDFLARE_R2_ACCESS_URL}/{config.CLOUDFLARE_R2_BUCKET_NAME}/{key}"
        return uri
        
    except Exception as e:
        r2_logger.error(f"Failed to upload preview GIF for video {video_id}: {e}")
        raise general_errors.ImageUploadError


def get_preview_gif_from_r2(video_id: str) -> bytes:
    """從 R2 獲取預覽 GIF"""
    key = f"talks/thumbnails/{video_id}/preview.gif"
    
    try:
        response = r2.meta.client.get_object(
            Bucket=config.CLOUDFLARE_R2_BUCKET_NAME,
            Key=key
        )
        return response['Body'].read()
        
    except Exception as e:
        r2_logger.error(f"Failed to get preview GIF for video {video_id}: {e}")
        raise general_errors.DatabaseError


def test_connection():
    try:
        buckets = r2.buckets.all()
        return True

    except Exception as e:
        r2_logger.error(e)
        raise general_errors.BucketListError


# def r2_upload_photo(file: UploadFile, group_id: int):

#     photo_id = str(uuid4())

#     try:
#         image = Image.open(file.file)
#         output = io.BytesIO()
#         image.save(output, format="WEBP")
#         output.seek(0)
#         image = output

#     except Exception:
#         raise general_errors.ImageConvertError
#     try:
#         s3 = boto3.resource('s3',
#                             endpoint_url=config.CLOUDFLARE_R2_ENDPOINT_URL,
#                             aws_access_key_id=config.CLOUDFLARE_R2_ACCESS_KEY_ID,
#                             aws_secret_access_key=config.CLOUDFLARE_R2_ACCESS_KEY_SECRET
#                             )

#         key = f'{group_id}/{photo_id}'

#         # 上傳時附加 Metadata，將群組作為 Metadata 的標籤
#         s3.meta.client.upload_fileobj(
#             image,
#             'products',
#             key,
#             ExtraArgs={
#                 'Metadata': {
#                     'group': group_id
#                 }
#             }
#         )

#     except Exception:
#         raise ImageUploadError

#     image = {
#         'filename': str(uuid4()),
#         "url": f"https://r2.kmt.studio/talks/{photo_id}"
#     }

#     return image
