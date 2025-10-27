import pytest
from fastapi.testclient import TestClient
from supabase import Client


@pytest.fixture(scope="module")
def setup_tags(db_client: Client):
    """
    Set up some tags for testing.
    """
    tags_data = [
        {"id": 9951, "name": "Python", "description": "Python programming language"},
        {"id": 9952, "name": "FastAPI", "description": "A modern, fast web framework"},
    ]
    db_client.table("tag_info").upsert(tags_data).execute()

    yield tags_data

    # Teardown
    db_client.table("tag_info").delete().in_("id", [9951, 9952]).execute()


def test_get_all_tags(client: TestClient, setup_tags):
    """
    Test GET /tags/all
    """
    response = client.get("/tags/all")
    assert response.status_code == 200
    json_response = response.json()
    assert json_response["count"] >= 2
    assert any(t["name"] == "Python" for t in json_response["data"])


def test_search_tags(client: TestClient, setup_tags):
    """
    Test GET /tags/search/{search_payload}
    """
    response = client.get("/tags/search/Fast")
    assert response.status_code == 200
    json_response = response.json()
    assert json_response["count"] >= 1
    assert json_response["data"][0]["name"] == "FastAPI"


def test_get_tag_by_id(client: TestClient, setup_tags):
    """
    Test GET /tags/{tag_id}
    """
    tag_id = setup_tags[0]["id"]
    response = client.get(f"/tags/{tag_id}")
    assert response.status_code == 200
    assert response.json()["name"] == "Python"


def test_create_tag(client: TestClient, admin_auth_headers: dict, db_client: Client):
    """
    Test POST /tags/create
    """
    payload = {"name": "JavaScript", "description": "A popular scripting language"}

    # Clean up before test
    db_client.table("tag_info").delete().eq("name", payload["name"]).execute()

    response = client.post("/tags/create", json=payload, headers=admin_auth_headers)

    assert response.status_code == 200
    json_response = response.json()
    assert json_response["name"] == "JavaScript"

    # Test creating a duplicate
    response_fail = client.post(
        "/tags/create", json=payload, headers=admin_auth_headers
    )
    assert response_fail.status_code == 409  # Conflict

    # Clean up after test
    db_client.table("tag_info").delete().eq("id", json_response["id"]).execute()


def test_update_tag_info(client: TestClient, admin_auth_headers: dict, setup_tags):
    """
    Test POST /tags/{tag_id}/update
    """
    tag_id = setup_tags[0]["id"]
    payload = {"description": "An updated description for Python"}
    response = client.post(
        f"/tags/{tag_id}/update", json=payload, headers=admin_auth_headers
    )

    assert response.status_code == 200
    assert response.json()["description"] == "An updated description for Python"


def test_delete_tag(client: TestClient, admin_auth_headers: dict, db_client: Client):
    """
    Test DELETE /tags/{tag_id}
    """
    tag_to_delete = {"id": 9953, "name": "ToDelete"}
    db_client.table("tag_info").upsert(tag_to_delete).execute()

    response = client.delete(f"/tags/{tag_to_delete['id']}", headers=admin_auth_headers)
    assert response.status_code == 200
    assert response.json() == True

    # Verify it's deleted
    response_get = client.get(f"/tags/{tag_to_delete['id']}")
    assert response_get.status_code == 404
