import pytest
from fastapi.testclient import TestClient
from supabase import Client


@pytest.fixture(scope="module")
def setup_tutors(db_client: Client):
    """
    Set up some tutors for testing.
    """
    tutors_data = [
        {"id": 9961, "name": "John Doe", "title": "Software Engineer"},
        {"id": 9962, "name": "Jane Smith", "title": "Data Scientist"},
    ]
    db_client.table("tutor_info").upsert(tutors_data).execute()

    yield tutors_data

    # Teardown
    db_client.table("tutor_info").delete().in_("id", [9961, 9962]).execute()


def test_get_all_tutors(client: TestClient, setup_tutors):
    """
    Test GET /tutors/all
    """
    response = client.get("/tutors/all")
    assert response.status_code == 200
    json_response = response.json()
    assert json_response["count"] >= 2
    assert any(t["name"] == "John Doe" for t in json_response["data"])


def test_search_tutors(client: TestClient, setup_tutors):
    """
    Test GET /tutors/search/{search_payload}
    """
    response = client.get("/tutors/search/Jane")
    assert response.status_code == 200
    json_response = response.json()
    assert json_response["count"] >= 1
    assert json_response["data"][0]["name"] == "Jane Smith"


def test_get_tutor_by_id(client: TestClient, setup_tutors):
    """
    Test GET /tutors/{tutor_id}
    """
    tutor_id = setup_tutors[0]["id"]
    response = client.get(f"/tutors/{tutor_id}")
    assert response.status_code == 200
    assert response.json()["name"] == "John Doe"


def test_create_tutor(client: TestClient, admin_auth_headers: dict, db_client: Client):
    """
    Test POST /tutors/create
    """
    payload = {
        "name": "Peter Jones",
        "title": "Product Manager",
        "description": "Manages products.",
    }

    response = client.post("/tutors/create", json=payload, headers=admin_auth_headers)

    assert response.status_code == 200
    json_response = response.json()
    assert json_response["name"] == "Peter Jones"

    # Clean up after test
    db_client.table("tutor_info").delete().eq("id", json_response["id"]).execute()


def test_update_tutor_info(client: TestClient, admin_auth_headers: dict, setup_tutors):
    """
    Test POST /tutors/{tutor_id}/update
    """
    tutor_id = setup_tutors[0]["id"]
    payload = {"title": "Senior Software Engineer"}
    response = client.post(
        f"/tutors/{tutor_id}/update", json=payload, headers=admin_auth_headers
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Senior Software Engineer"


def test_delete_tutor(client: TestClient, admin_auth_headers: dict, db_client: Client):
    """
    Test DELETE /tutors/{tutor_id}
    """
    tutor_to_delete = {"id": 9963, "name": "ToDelete"}
    db_client.table("tutor_info").upsert(tutor_to_delete).execute()

    response = client.delete(
        f"/tutors/{tutor_to_delete['id']}", headers=admin_auth_headers
    )
    assert response.status_code == 200
    assert response.json() == True

    # Verify it's deleted
    response_get = client.get(f"/tutors/{tutor_to_delete['id']}")
    assert response_get.status_code == 404
