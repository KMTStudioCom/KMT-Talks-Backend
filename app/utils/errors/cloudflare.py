from fastapi import HTTPException, status

# Cloudflare Errors
RequestsPostError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Requests Post Error."
)

GetUploadLinkError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Get Upload Link Error."
)

GetSignedURLsError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Get Signed URLs Error."
)

ImageConvertError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Image Convert Error."
)

ImageUploadError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Image Upload Error."
)

NotImageError = HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST, detail="Not Image Error."
)

BucketListError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Bucket List Error."
)

CaptionUploadError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Caption Upload Error."
)

CaptionQueryError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Caption Query Error."
)

VideoDeleteError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Video Delete Failed."
)

ImageDeleteError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Image Delete Failed."
)

AnalyticsQueryError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    detail="Cloudflare Analytics Query Error.",
)
