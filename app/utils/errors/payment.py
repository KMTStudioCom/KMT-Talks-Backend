from fastapi import HTTPException, status

# Coupon Errors
CouponNotFoundError = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND, detail="Coupon Not Found."
)
CouponInvalidError = HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST, detail="Coupon is Invalid."
)
CouponExpiredError = HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST, detail="Coupon is Expired."
)
CouponUsageLimitError = HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST, detail="Coupon Usage Limit Reached."
)
CouponUserLimitError = HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST, detail="User Coupon Usage Limit Reached."
)
CouponAlreadyDisabledError = HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST, detail="Coupon Already Disabled."
)
CouponCreateError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    detail="Failed to create coupon.",
)

# Transaction Errors
AddTransactionRecordError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    detail="Add Transaction Record Error.",
)
UpdateBalanceError = HTTPException(
    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    detail="Update Balance Error.",
)
