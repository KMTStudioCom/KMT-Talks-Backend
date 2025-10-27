import jwt
from fastapi import APIRouter, Depends, UploadFile, HTTPException, status
from typing import Union
from pydantic import PositiveInt

from app.utils.access.schemas import User_Data

from .schemas import (
    Transaction_Data,
    Transaction_Query_Response_Data,
    Transaction_Pagination,
    Transaction_Error_Response,
)
from app.utils.logger import logger
from app.utils.access import verify_token, verify_permission, Token_Data
from app.utils.supabase import tutor_info_db
from app.utils import errors as general_errors
from app.utils.cloudflare import r2

from .services import (
    get_all_txs_by_uid,
    get_tx_by_txid,
    get_tx_by_alias,
)

router = APIRouter()
tutors_logger = logger.getChild("tx")

"""
- get all txs by uid with pagination
- get tx by txid
- get tx by alias from address book db
"""


@router.get(
    "/list/{payload}",
    response_model=Transaction_Query_Response_Data,
)
async def list_transactions_by_uid(
    payload: str,
    pagination: Transaction_Pagination = Depends(),
    user_data: User_Data = Depends(verify_token),
):
    """
    List transactions endpoint for retrieving a user's transactions with pagination.

    Functionality:
    - Retrieves all transactions related to a specific user
    - Supports pagination for better performance
    - Verifies the requester has appropriate access rights
    - Special 'me' payload to fetch current user's transactions

    Parameters:
    - payload: User ID whose transactions are being requested, or 'me' for current user
    - pagination: Pagination parameters (page number and items per page)
    - user_data: User token data containing authentication information

    Usage:
    This endpoint requires a valid user authentication token.
    Please include a valid JWT token in the request header.

    Returns:
    - Response with the following structure:
      * data: List of transaction records
      * count: Total number of transactions

    Error handling:
    - If user lacks permission: raises PermissionDenied error
    - If query fails: raises QueryError
    """
    # 處理特殊的 'me' 參數，從 JWT 獲取用戶 ID
    uid = user_data.uid if payload == "me" else payload

    # 驗證是否為該用戶本人或管理員
    if uid != user_data.uid and not verify_permission(
        user_data.uid, 0, "VIEW_ALL_TRANSACTIONS"
    ):
        raise general_errors.PermissionDeniedError

    transactions = get_all_txs_by_uid(uid, pagination.page, pagination.items_per_page)
    return transactions


@router.get(
    "/id/{txid}",
    response_model=Transaction_Data,
)
async def get_transaction_by_id(
    txid: str,
    user_data: User_Data = Depends(verify_token),
):
    """
    Transaction details endpoint for retrieving a specific transaction by ID.

    Functionality:
    - Retrieves detailed information about a specific transaction
    - Verifies the requester has appropriate access rights (participant or admin)

    Parameters:
    - txid: Transaction ID to retrieve
    - user_data: User token data containing authentication information

    Usage:
    This endpoint requires a valid user authentication token.
    Please include a valid JWT token in the request header.

    Returns:
    - Transaction data with details including sender, recipient, amount, and metadata

    Error handling:
    - If user lacks permission: raises PermissionDenied error
    - If transaction not found: raises NotFoundError
    - If query fails: raises QueryError
    """
    transaction = get_tx_by_txid(txid)

    # 驗證是否為交易相關方或管理員
    if (
        user_data.uid != transaction.get("from")
        and user_data.uid != transaction.get("to")
        and not verify_permission(user_data.uid, 0, "VIEW_ALL_TRANSACTIONS")
    ):
        raise general_errors.PermissionDeniedError

    return transaction


# @router.get(
#     "/alias/{alias}",
#     response_model=list[Transaction_Data],
#     responses={
#         200: {"model": list[Transaction_Data], "description": "成功取得與別名關聯的交易"},
#         401: {"model": Transaction_Error_Response, "description": "未授權的訪問"},
#         403: {"model": Transaction_Error_Response, "description": "無權限訪問此資源"},
#         404: {"model": Transaction_Error_Response, "description": "找不到指定別名"},
#         500: {"model": Transaction_Error_Response, "description": "服務器內部錯誤"}
#     },
#     summary="根據別名查詢交易",
#     description="根據地址簿別名查詢相關交易記錄（僅限管理員使用）。"
# )
# async def get_transactions_by_alias(
#     alias: str,
#     user_data: User_Data = Depends(verify_token),
# ):
#     """
#     Alias lookup endpoint for retrieving transactions associated with an address book alias.

#     Functionality:
#     - Finds a user ID associated with the provided alias
#     - Retrieves all transactions for that user
#     - Restricted to administrators only

#     Parameters:
#     - alias: Address book alias to look up
#     - user_data: User token data containing authentication information

#     Usage:
#     This endpoint requires a valid administrator authentication token.
#     Please include a valid JWT token in the request header.

#     Returns:
#     - List of transaction records associated with the alias

#     Error handling:
#     - If user lacks permission: raises PermissionDenied error
#     - If alias not found: raises NotFoundError
#     - If query fails: raises QueryError
#     """
#     # 只有管理員可以通過別名查詢交易
#     if not verify_permission(user_data.uid, 0, "VIEW_ALL_TRANSACTIONS"):
#         raise general_errors.PermissionDenied

#     transactions = get_tx_by_alias(alias)
#     return transactions
