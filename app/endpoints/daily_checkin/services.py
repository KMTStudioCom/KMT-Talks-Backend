from pydantic import PositiveInt
from datetime import datetime

from app.utils.logger import logger
from app.utils.access import verify_token, verify_permission, Token_Data
from app.utils.supabase import daily_checkin_db
from app.utils import errors as general_errors
from datetime import timedelta

checkin_logger = logger.getChild("checkin")


def date_to_timestampz(start: datetime, end: datetime):
    return (start.isoformat(), end.isoformat())


def query_today_checkin(uid: str):
    try:
        (today_start, tomorrow_start) = date_to_timestampz(
            datetime.now().replace(hour=0, minute=0, second=0, microsecond=0),
            datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            + timedelta(days=1),
        )

        response = (
            daily_checkin_db.select("date")
            .eq("uid", uid)
            .gte("date", today_start)
            .lt("date", tomorrow_start)
            .execute()
            .data
        )
    except Exception as e:
        checkin_logger.error(e)
        raise general_errors.QueryError

    if response != []:
        return response[0]["date"]

    return None


def query_this_month_checkin(uid: str):
    try:
        current_date = datetime.now()
        first_day_of_month = current_date.replace(
            day=1, hour=0, minute=0, second=0, microsecond=0
        )

        # Calculate the first day of next month
        if current_date.month == 12:
            first_day_of_next_month = current_date.replace(
                year=current_date.year + 1,
                month=1,
                day=1,
                hour=0,
                minute=0,
                second=0,
                microsecond=0,
            )
        else:
            first_day_of_next_month = current_date.replace(
                month=current_date.month + 1,
                day=1,
                hour=0,
                minute=0,
                second=0,
                microsecond=0,
            )

        (month_start, next_month_start) = date_to_timestampz(
            first_day_of_month, first_day_of_next_month
        )

        response = (
            daily_checkin_db.select("date")
            .eq("uid", uid)
            .gte("date", month_start)
            .lt("date", next_month_start)
            .order("date", desc=True)
            .execute()
            .data
        )
    except Exception as e:
        checkin_logger.error(e)
        raise general_errors.QueryError

    return response


def create_checkin_record(uid: str):
    try:
        response = daily_checkin_db.insert({"uid": uid}).execute().data
    except Exception as e:
        checkin_logger.error(e)
        raise general_errors.QueryError

    return response


def query_last_checkin(uid: str):
    try:
        response = (
            daily_checkin_db.select("date")
            .eq("uid", uid)
            .order("date", desc=True)
            .limit(1)
            .execute()
            .data
        )
    except Exception as e:
        checkin_logger.error(e)
        raise general_errors.QueryError

    if response != []:
        response = response[0]["date"]
        return response

    return None
