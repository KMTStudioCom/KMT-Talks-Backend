import pytest
from fastapi.testclient import TestClient
from supabase import Client


@pytest.fixture(scope="module")
def setup_course_and_contents(db_client: Client):
    """
    Set up a course and multiple content items for testing.
    """
    course_data = {
        "id": 9911,
        "name": "Test Course for Content",
        "group_id": 1,
        "enable": True,
    }
    contents_data = [
        {
            "id": 99111,
            "course_id": 9911,
            "title": "Content 1",
            "type": "video",
            "status": "available",
            "order": 1,
        },
        {
            "id": 99112,
            "course_id": 9911,
            "title": "Content 2",
            "type": "video",
            "status": "pending",
            "order": 2,
        },
        {
            "id": 99113,
            "course_id": 9911,
            "title": "Content 3",
            "type": "quiz",
            "status": "available",
            "order": 3,
        },
    ]

    db_client.table("courses").upsert(course_data).execute()
    db_client.table("contents").upsert(contents_data).execute()

    yield {"course_id": 9911, "contents": contents_data}

    # Teardown
    db_client.table("contents").delete().eq("course_id", 9911).execute()
    db_client.table("courses").delete().eq("id", 9911).execute()


def test_get_all_contents_in_course(client: TestClient, setup_course_and_contents):
    """
    Test GET /course/{course_id}/content/all
    """
    course_id = setup_course_and_contents["course_id"]
    response = client.get(f"/course/{course_id}/content/all")

    assert response.status_code == 200
    json_response = response.json()
    assert json_response["count"] == 3
    assert len(json_response["data"]) == 3
    assert json_response["data"][0]["title"] == "Content 1"


def test_get_content_info(client: TestClient, setup_course_and_contents):
    """
    Test GET /course/content/{content_id}/info
    """
    content_id = setup_course_and_contents["contents"][0]["id"]
    response = client.get(f"/course/content/{content_id}/info")

    assert response.status_code == 200
    json_response = response.json()
    assert json_response["title"] == "Content 1"
    assert json_response["id"] == content_id


def test_create_content(
    client: TestClient,
    admin_auth_headers: dict,
    setup_course_and_contents,
    db_client: Client,
):
    """
    Test POST /course/{course_id}/content/create
    """
    course_id = setup_course_and_contents["course_id"]
    payload = {
        "title": "New Content",
        "type": "video",
        "description": "A new video content.",
        "data": "new_video_uid",
    }

    response = client.post(
        f"/course/{course_id}/content/create", json=payload, headers=admin_auth_headers
    )

    assert response.status_code == 200
    json_response = response.json()
    assert json_response["title"] == "New Content"
    assert json_response["course_id"] == course_id

    # Clean up
    db_client.table("contents").delete().eq("id", json_response["id"]).execute()


def test_update_content_info(
    client: TestClient, admin_auth_headers: dict, setup_course_and_contents
):
    """
    Test POST /course/content/{content_id}/update
    """
    content_id = setup_course_and_contents["contents"][0]["id"]
    payload = {"title": "Updated Content Title", "status": "pending"}

    response = client.post(
        f"/course/content/{content_id}/update", json=payload, headers=admin_auth_headers
    )

    assert response.status_code == 200
    json_response = response.json()
    assert json_response["title"] == "Updated Content Title"
    assert json_response["status"] == "pending"


def test_delete_content(
    client: TestClient,
    admin_auth_headers: dict,
    setup_course_and_contents,
    db_client: Client,
):
    """
    Test DELETE /course/content/{content_id}
    """
    # Create a content to be deleted
    content_to_delete = {
        "id": 99114,
        "course_id": setup_course_and_contents["course_id"],
        "title": "To Be Deleted",
        "type": "video",
    }
    db_client.table("contents").upsert(content_to_delete).execute()

    response = client.delete(
        f"/course/content/{content_to_delete['id']}", headers=admin_auth_headers
    )
    assert response.status_code == 200
    assert response.json() == True

    # Verify it's deleted
    get_response = client.get(f"/course/content/{content_to_delete['id']}/info")
    assert get_response.status_code == 404
