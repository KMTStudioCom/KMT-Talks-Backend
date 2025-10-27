from pydantic import PositiveInt

from app.utils.logger import logger
from app.utils.access import verify_token, verify_permission, Token_Data
from app.utils.supabase import tutor_info_db, transactions_db, address_book_db
from app.utils import errors as general_errors

tx_logger = logger.getChild("transactions")


def get_all_txs_by_uid(uid: str, page: PositiveInt, items_per_page: PositiveInt):
    """
    Retrieves all transactions for a specific user with pagination support.

    Functionality:
    - Fetches both sent and received transactions for the user
    - Combines and sorts results by creation date (newest first)
    - Applies pagination to the combined results

    Parameters:
    - uid: User ID whose transactions are being requested
    - page: Page number for pagination
    - items_per_page: Number of items to include per page

    Returns:
    - Dictionary containing:
      * data: List of paginated transaction records
      * count: Total number of transactions

    Error handling:
    - If query fails: raises QueryError
    """
    try:
        _offset = (page - 1) * items_per_page

        all_txs = (
            transactions_db.select("*")
            .or_("from.eq.{0},to.eq.{0}".format(uid))
            .execute()
            .data
        )

        # 手動排序
        all_txs.sort(key=lambda x: x.get("created_at", ""), reverse=True)

        # 手動分頁
        start_idx = _offset
        end_idx = start_idx + items_per_page
        paginated_txs = all_txs[start_idx:end_idx]

        return {"data": paginated_txs, "count": len(all_txs)}
    except Exception as e:
        tx_logger.error(e)
        raise general_errors.QueryError


def get_tx_by_txid(txid: str):
    """
    Retrieves a specific transaction by its transaction ID.

    Functionality:
    - Queries the transaction database using the provided transaction ID
    - Validates that the transaction exists

    Parameters:
    - txid: Transaction ID to retrieve

    Returns:
    - Transaction data record with all details

    Error handling:
    - If transaction not found: raises NotFoundError
    - If query fails: raises QueryError
    """
    try:
        response = transactions_db.select("*").eq("txid", txid).execute()

        if not response.data:
            raise general_errors.NotFoundError

        return response.data[0]
    except Exception as e:
        tx_logger.error(e)
        raise general_errors.QueryError


def get_tx_by_alias(alias: str):
    """
    Retrieves transactions associated with an address book alias.

    Functionality:
    - Looks up a user ID from the address book using the provided alias
    - Fetches both sent and received transactions for that user
    - Combines results into a single list

    Parameters:
    - alias: Address book alias to look up

    Returns:
    - List of transaction records associated with the alias

    Error handling:
    - If alias not found: raises NotFoundError
    - If query fails: raises QueryError
    """
    try:
        # 首先查詢別名對應的uid
        address_response = address_book_db.select("uid").eq("alias", alias).execute()

        if not address_response.data:
            raise general_errors.NotFoundError

        uid = address_response.data[0]["uid"]

        all_txs = (
            transactions_db.select("*")
            .or_("from.eq.{0},to.eq.{0}".format(uid))
            .execute()
            .data
        )

        return all_txs
    except Exception as e:
        tx_logger.error(e)
        raise general_errors.QueryError
