import pytest
from fastapi.testclient import TestClient
from supabase import Client


@pytest.fixture(scope="module")
def setup_categories(db_client: Client):
    """
    Set up some categories for testing.
    """
    category_1 = {"id": 9901, "name": "Test Category 1", "description": "Desc 1"}
    category_2 = {"id": 9902, "name": "Test Category 2", "description": "Desc 2"}

    db_client.table("category_info").upsert([category_1, category_2]).execute()

    yield [category_1, category_2]

    # Teardown
    db_client.table("category_info").delete().in_("id", [9901, 9902]).execute()


def test_get_all_category(client: TestClient, setup_categories):
    """
    Test GET /category/all
    """
    response = client.get("/category/all")
    assert response.status_code == 200
    json_response = response.json()
    assert json_response["count"] >= 2
    assert any(c["name"] == "Test Category 1" for c in json_response["data"])


def test_get_category_info(client: TestClient, setup_categories):
    """
    Test GET /category/{category_payload}/info
    """
    category_id = setup_categories[0]["id"]
    response = client.get(f"/category/{category_id}/info")
    assert response.status_code == 200
    json_response = response.json()
    assert json_response["name"] == "Test Category 1"

    category_name = setup_categories[1]["name"]
    response = client.get(f"/category/{category_name}/info")
    assert response.status_code == 200
    json_response = response.json()
    assert json_response["id"] == setup_categories[1]["id"]


def test_create_category(
    client: TestClient, admin_auth_headers: dict, db_client: Client
):
    """
    Test POST /category/create
    """
    payload = {"name": "Newly Created Category", "description": "A fresh category."}

    # Clean up before test
    db_client.table("category_info").delete().eq("name", payload["name"]).execute()

    response = client.post("/category/create", json=payload, headers=admin_auth_headers)

    assert response.status_code == 200
    json_response = response.json()
    assert json_response["name"] == payload["name"]

    # Test creating a category that already exists
    response_fail = client.post(
        "/category/create", json=payload, headers=admin_auth_headers
    )
    assert response_fail.status_code == 409  # Conflict

    # Clean up after test
    db_client.table("category_info").delete().eq("id", json_response["id"]).execute()


def test_update_category(
    client: TestClient, admin_auth_headers: dict, setup_categories
):
    """
    Test POST /category/{category_payload}/update
    """
    category_id = setup_categories[0]["id"]
    payload = {"name": "Updated Category Name"}

    response = client.post(
        f"/category/{category_id}/update", json=payload, headers=admin_auth_headers
    )

    assert response.status_code == 200
    json_response = response.json()
    assert json_response["name"] == "Updated Category Name"


def test_delete_category(
    client: TestClient, admin_auth_headers: dict, db_client: Client
):
    """
    Test DELETE /category/{category_payload}
    """
    # Create a category to delete
    category_to_delete = {"id": 9903, "name": "To Be Deleted"}
    db_client.table("category_info").upsert(category_to_delete).execute()

    response = client.delete(
        f"/category/{category_to_delete['id']}", headers=admin_auth_headers
    )
    assert response.status_code == 200
    assert response.json() == {"status": "success"}

    # Verify it's deleted
    response_get = client.get(f"/category/{category_to_delete['id']}/info")
    assert response_get.status_code == 404  # Not Found


def test_search_category(client: TestClient, setup_categories):
    """
    Test GET /category/search/{search_payload}
    """
    response = client.get("/category/search/Test Category")
    assert response.status_code == 200
    json_response = response.json()
    assert json_response["count"] >= 2

    response = client.get("/category/search/Desc 1")
    assert response.status_code == 200
    json_response = response.json()
    assert json_response["count"] >= 1
    assert json_response["data"][0]["name"] == "Test Category 1"
