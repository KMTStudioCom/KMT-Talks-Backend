from pydantic import PositiveInt

from app.utils.logger import logger
from app.utils.access import verify_token, verify_permission, Token_Data
from app.utils.supabase import user_info_db, portfolio_db
from app.utils import errors as general_errors
from app.endpoints.activity.services import get_user_started_course_view_logs_by_uid

from .schemas import Portfolio_Update_Data


portfolio_logger = logger.getChild("portfolio")


def get_general_info_by_uid(uid: str):

    try:
        basic_info = (
            portfolio_db.select("uid, alias, display_name, description, links")
            .eq("uid", uid)
            .execute()
        )
    except Exception as e:
        portfolio_logger.error(e)
        raise general_errors.QueryError

    portfolio_logger.info(basic_info.data)

    if basic_info.data == []:
        try:
            display_name = user_info_db.select("name").eq("uid", uid).execute()
        except Exception as e:
            portfolio_logger.error(e)
            raise general_errors.QueryError

    if basic_info.data != []:
        if basic_info.data[0].get("display_name") == None:
            try:
                display_name = user_info_db.select("name").eq("uid", uid).execute()
            except Exception as e:
                portfolio_logger.error(e)
                raise general_errors.QueryError

    if basic_info.data != []:
        # Ensure None values are converted to appropriate defaults
        data = basic_info.data[0]
        response = {
            "uid": data.get("uid"),
            "alias": data.get("alias") or "",  # Convert None to empty string
            "display_name": data.get("display_name"),
            "description": data.get("description")
            or "",  # Convert None to empty string
            "links": data.get("links") or [],  # Convert None to empty list
        }
    else:
        response = {
            "uid": uid,
            "display_name": display_name.data[0].get("name"),
            "description": "",
            "links": [],
            "alias": "",
        }
    return response


def get_archivement_list_by_uid(uid: str):
    return []


def get_recent_talks_activity_list_by_uid(uid: str):
    return get_user_started_course_view_logs_by_uid(uid=uid, page=1, items_per_page=5)


def get_recent_events_activity_list_by_uid(uid: str):
    return []


def update_portfolio_by_uid(uid: str, payload: Portfolio_Update_Data):

    try:
        portfolio_db.upsert(
            {
                "uid": uid,
                "display_name": payload.display_name,
                "description": payload.description,
                "links": payload.links,
                "alias": payload.alias,
            },
            on_conflict="uid",
        ).execute()
    except Exception as e:
        portfolio_logger.error(e)
        raise general_errors.QueryError
