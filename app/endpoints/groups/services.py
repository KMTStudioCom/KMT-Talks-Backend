from app.utils.supabase import courses_db
from pydantic import PositiveInt
from typing import List

from app.utils.config import config
from app.utils.logger import logger
from app.utils.supabase import group_images_db, tag_info_db, group_tags_db, groups_db
from app.utils import errors as general_errors

groups_logger = logger.getChild("groups")


def get_group_courses_with_offset_and_limit(
    group_id: int,
    page: PositiveInt,
    items_per_page: PositiveInt,
    non_enabled_course: bool = False,
):

    _offset = (page - 1) * items_per_page

    query = courses_db.select("*, tutor_info(*), tag_info(*)", count="exact").eq(
        "group_id", group_id
    )

    # Apply enable filter based on non_enabled_course parameter
    if not non_enabled_course:
        query = query.eq("enable", True)  # Default to only show enabled courses

    courses = query.order("id").offset(_offset).limit(items_per_page).execute()

    for course in courses.data:
        course["tutors"] = course.pop("tutor_info")
        course["tags"] = course.pop("tag_info")

        # Set default banner_uri if None
        if course.get("banner_uri") is None:
            course["banner_uri"] = f"{config.FRONTEND_URL}/course/{course['id']}/og"

    return courses


def get_group_courses_count(group_id: int, non_enabled_course: bool = False) -> int:
    try:
        query = courses_db.select("", count="exact").eq("group_id", group_id)

        if non_enabled_course:
            # Include disabled courses when explicitly requested
            query = query.eq("enable", False)
        else:
            # Default to only count enabled courses
            query = query.eq("enable", True)

        courses = query.execute().count
    except Exception as e:
        groups_logger.error(e)
        raise general_errors.DatabaseError

    return courses


def get_all_images_in_group_with_offset_and_limit(
    group_id: int, page: PositiveInt, items_per_page: PositiveInt
):

    _offset = (page - 1) * items_per_page

    try:
        images = (
            group_images_db.select("*", count="exact")
            .order("image_id")
            .offset(_offset)
            .eq("group_id", group_id)
            .limit(items_per_page)
            .execute()
        )

    except Exception as e:
        groups_logger.error(e)
        raise general_errors.DatabaseError

    return images


def get_all_groups_with_offset_and_limit(
    page: PositiveInt, items_per_page: PositiveInt
):

    _offset = (page - 1) * items_per_page

    groups = (
        groups_db.select("*, tag_info(*)", count="exact")
        .order("id")
        .offset(_offset)
        .limit(items_per_page)
        .execute()
    )

    for group in groups.data:
        group["tags"] = group.pop("tag_info")

    return groups


def update_group_tags(group_id: int, tags: List[PositiveInt]) -> bool:

    # check if all the tags are exist in tag_info_db
    try:
        tag_info = tag_info_db.select("id").in_("id", tags).execute().data
    except Exception as e:
        groups_logger.error(f"Failed to get tag info: {str(e)}")
        raise general_errors.DatabaseError

    if len(tag_info) != len(tags):

        groups_logger.error("Tag not found")
        raise general_errors.TagNotExistsError

    # get all the existing tags for the group
    try:
        current_tags = (
            group_tags_db.select("tag_id").eq("group_id", group_id).execute().data
        )
    except Exception as e:
        groups_logger.error(f"Failed to get existing tags: {str(e)}")
        raise general_errors.DatabaseError

    # for tags in the input list, check if the tag is already in the group_tags_db
    # if not, add the tag to the group_tags_db
    # if the tag is already in the group_tags_db, skip
    # if the tag is not in the input list, remove the tag from the group_tags_db

    tags_to_add = []
    tags_to_remove = []

    for tag in tags:
        if tag not in [t["tag_id"] for t in current_tags]:
            tags_to_add.append({"group_id": group_id, "tag_id": tag})

    for tag in current_tags:
        if tag["tag_id"] not in tags:
            tags_to_remove.append(tag["tag_id"])
    # update the group_tags_db
    try:
        if tags_to_remove:
            group_tags_db.delete().eq("group_id", group_id).in_(
                "tag_id", tags_to_remove
            ).execute()

        if tags_to_add:
            group_tags_db.upsert(tags_to_add).execute()

    except Exception as e:
        groups_logger.error(f"Failed to update tags: {str(e)}")
        raise general_errors.DatabaseError

    return True


def get_group_tags_by_group_id(group_id: int):
    try:
        tags_raw = (
            group_tags_db.select("tag_id, tag_info(*)")
            .eq("group_id", group_id)
            .execute()
            .data
        )

        tags = []

        for tag in tags_raw:
            tags.append(tag["tag_info"])
            tags[-1]["id"] = tag["tag_id"]

    except Exception as e:
        groups_logger.error(f"Failed to get tags for group {group_id}: {str(e)}")
        raise general_errors.DatabaseError

    response = tags
    return response
