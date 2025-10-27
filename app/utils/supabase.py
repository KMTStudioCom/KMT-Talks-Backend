import os
from supabase import create_client, Client
from supabase.client import ClientOptions

from app.utils.config import config
from app.utils.logger import logger
from app.utils import errors as general_errors
from app.utils.db_wrapper import create_retryable_client
from app.utils.retry import db_retry

supabase_logger = logger.getChild("supabase")

# Create the original clients
_original_supabase: Client = create_client(
    supabase_key=config.SUPABASE_SERVICE_KEY,
    supabase_url=config.SUPABASE_URL,
    options=ClientOptions(
        schema=config.DATABASE_SCHEMA,
    ),
)

_original_kmt_studio_supabase: Client = create_client(
    supabase_key=config.KMT_SUPABASE_ANOS_KEY, supabase_url=config.KMT_SUPABASE_URL
)

# Wrap with retry functionality
supabase = create_retryable_client(_original_supabase)
kmt_studio_supabase = create_retryable_client(_original_kmt_studio_supabase)

# All table references now have automatic retry functionality
user_info_db = supabase.table("user_info")
groups_db = supabase.table("groups")
permissions_db = supabase.table("permissions")
role_permission_db = supabase.table("role_permission")
roles_db = supabase.table("roles")
user_roles_db = supabase.table("user_roles")
courses_db = supabase.table("courses")
contents_db = supabase.table("contents")
private_courses_viewable_db = supabase.table("private_courses_viewable")
group_images_db = supabase.table("group_images")
user_content_view_logs_db = supabase.table("user_content_view_logs")
user_login_logs_db = supabase.table("user_login_logs")
user_course_view_logs_db = supabase.table("user_course_view_logs")
category_info_db = supabase.table("category_info")
category_courses_db = supabase.table("category_courses")
landing_page_db = supabase.table("landing_page")
course_tutors_db = supabase.table("course_tutors")
course_tags_db = supabase.table("course_tags")
tutor_info_db = supabase.table("tutor_info")
tag_info_db = supabase.table("tag_info")
group_tags_db = supabase.table("group_tags")
daily_checkin_db = supabase.table("daily_checkin")
coupon_db = supabase.table("coupon")
transactions_db = supabase.table("transactions")
user_unlocked_courses_db = supabase.table("user_unlocked_courses")
address_book_db = supabase.table("address_book")
portfolio_db = supabase.table("portfolio")
waitlist_db = supabase.table("waitlist")
content_view_mins_db = supabase.table("content_view_mins")
course_contribution_db = supabase.table("course_contribution")
contribution_mail_address_db = supabase.table("contribution_mail_address")

# Auth objects with retry functionality
auth = supabase.auth
kmt_studio_auth = kmt_studio_supabase.auth

# # test connection
# def test_connection(supabase_client: Client) -> bool:
#     try:
#         supabase_client.table("hi").select().execute()
#         return True
#     except Exception as e:
#         print(e)
#         return False

# test_connection(supabase)
# test_connection(kmt_studio_supabase)


@db_retry
def content_order_update_apply(course_id: int, update_data: list):
    """Update content order with automatic retry functionality."""
    updates_json = []

    for update in update_data:
        updates_json.append(
            {"content_id": update.content_id, "new_order": update.order}
        )

    try:
        result = supabase.schema(config.DATABASE_SCHEMA).rpc(
            "update_content_order",
            {"input_course_id": course_id, "content_updates": updates_json},
        )
        return True

    except Exception as e:
        supabase_logger.error(f"Content order update failed: {e}")
        raise general_errors.UpdateContentOrderError
