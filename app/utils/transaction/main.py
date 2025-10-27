from app.utils.config import config
from app.utils.logger import logger
from app.utils import errors as general_errors
import uuid
import hashlib
import json
from datetime import datetime


from app.utils.supabase import (
    transactions_db,
    address_book_db,
    coupon_db,
    user_unlocked_courses_db,
    user_info_db,
)

transaction_logger = logger.getChild("transaction")


def cal_txid(
    from_uid: str,
    to_uid: str,
    value: int,
    original_value: int = None,
    coupon_id: str = None,
    data: dict = None,
):
    now = datetime.now()
    # Collect all transaction data
    tx_data = {
        "from": from_uid,
        "to": to_uid,
        "value": value,
        "timestamp": now.isoformat(),
    }

    if original_value:
        tx_data["original_value"] = original_value

    if coupon_id:
        tx_data["coupon_id"] = coupon_id

    if data:
        tx_data["data"] = data

    # Convert the data to a consistent string format and hash it
    data_str = json.dumps(tx_data, sort_keys=True)
    tx_hash = hashlib.sha256(data_str.encode()).hexdigest()

    return tx_hash


def add_transaction_record(
    from_uid: str,
    to_uid: str,
    value: int,
    original_value: int = None,
    coupon_id: str = None,
    data: dict = None,
):
    def is_valid_uuid(val):
        try:
            uuid.UUID(str(val))
            return True
        except ValueError:
            return False

    if not is_valid_uuid(from_uid):

        _from_uid = address_book_db.select("uid").eq("alias", from_uid).execute()

        if _from_uid == []:

            transaction_logger.error(f"Invalid UUID: from_uid={from_uid}")
            raise general_errors.ValidationError("Invalid UUID format")

        from_uid = _from_uid.data[0].get("uid")

    if not is_valid_uuid(to_uid):

        print(to_uid)
        _to_uid = address_book_db.select("uid").eq("alias", to_uid).execute()
        print(_to_uid)

        if _to_uid.data == []:
            transaction_logger.error(f"Invalid UUID: to_uid={to_uid}")
            raise general_errors.ValidationError("Invalid UUID format")

        to_uid = _to_uid.data[0].get("uid")

    insert_data = {
        "from": from_uid,
        "to": to_uid,
        "value": value,
    }

    if original_value:
        insert_data["original_value"] = original_value

    if coupon_id:
        insert_data["coupon"] = coupon_id

    if data:
        insert_data["data"] = data

    txid = cal_txid(
        from_uid=from_uid,
        to_uid=to_uid,
        value=value,
        original_value=original_value,
        coupon_id=coupon_id,
        data=data,
    )

    insert_data["txid"] = txid

    try:
        tx_record = transactions_db.insert(insert_data).execute()
    except Exception as e:
        transaction_logger.error(e)
        raise general_errors.AddTransactionRecordError

    tx_record = tx_record.data[0]

    tx_record.pop("id")

    return tx_record
