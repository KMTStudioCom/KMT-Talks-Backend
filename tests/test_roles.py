import pytest
from fastapi.testclient import TestClient
from supabase import Client


@pytest.fixture(scope="module")
def setup_group_for_roles(db_client: Client, admin_user, test_user):
    """
    Set up a group and a user within it for role management testing.
    """
    group_data = {
        "id": 9941,
        "name": "Test Group for Roles",
        "owner": admin_user["uid"],
    }
    db_client.table("groups").upsert(group_data).execute()

    # Ensure test_user has no roles in this group initially
    db_client.table("user_roles").delete().eq("uid", test_user["uid"]).eq(
        "group_id", 9941
    ).execute()

    yield {"group_id": 9941}

    # Teardown
    db_client.table("user_roles").delete().eq("group_id", 9941).execute()
    db_client.table("groups").delete().eq("id", 9941).execute()


def test_get_all_roles(client: TestClient, admin_auth_headers: dict):
    """
    Test GET /role/all
    """
    response = client.get("/role/all", headers=admin_auth_headers)
    assert response.status_code == 200
    json_response = response.json()
    assert len(json_response["data"]) > 0
    assert any(r["name"] == "super_admin" for r in json_response["data"])


def test_get_role_info(client: TestClient, admin_auth_headers: dict):
    """
    Test GET /role/{role_payload}/info
    """
    # By ID
    response_by_id = client.get(
        "/role/1/info", headers=admin_auth_headers
    )  # super_admin
    assert response_by_id.status_code == 200
    assert response_by_id.json()["name"] == "super_admin"

    # By Name
    response_by_name = client.get("/role/member/info", headers=admin_auth_headers)
    assert response_by_name.status_code == 200
    assert response_by_name.json()["role_id"] == 5


def test_grant_role(
    client: TestClient, admin_auth_headers: dict, setup_group_for_roles, test_user
):
    """
    Test POST /role/grant
    """
    group_id = setup_group_for_roles["group_id"]
    payload = {
        "target_uid": test_user["uid"],
        "target_group_id": group_id,
        "role_payload": "admin",  # Grant admin role (id 4)
    }

    response = client.post("/role/grant", json=payload, headers=admin_auth_headers)

    assert response.status_code == 200
    json_response = response.json()
    assert len(json_response["roles"]) == 1
    assert json_response["roles"][0]["name"] == "admin"


def test_grant_role_already_granted(
    client: TestClient, admin_auth_headers: dict, setup_group_for_roles, test_user
):
    """
    Test POST /role/grant for a role that is already granted.
    """
    # This test assumes the previous test ran and the user is now an admin.
    group_id = setup_group_for_roles["group_id"]
    payload = {
        "target_uid": test_user["uid"],
        "target_group_id": group_id,
        "role_payload": "admin",
    }

    response = client.post("/role/grant", json=payload, headers=admin_auth_headers)
    assert response.status_code == 409  # Conflict


def test_revoke_role(
    client: TestClient, admin_auth_headers: dict, setup_group_for_roles, test_user
):
    """
    Test POST /role/revoke
    """
    # This test assumes the user is an admin from the grant test.
    group_id = setup_group_for_roles["group_id"]
    payload = {
        "target_uid": test_user["uid"],
        "target_group_id": group_id,
        "role_payload": "admin",
    }

    response = client.post("/role/revoke", json=payload, headers=admin_auth_headers)

    assert response.status_code == 200
    json_response = response.json()
    assert len(json_response["roles"]) == 0


def test_revoke_role_not_granted(
    client: TestClient, admin_auth_headers: dict, setup_group_for_roles, test_user
):
    """
    Test POST /role/revoke for a role that the user does not have.
    """
    # This test assumes the previous test ran and the user has no roles.
    group_id = setup_group_for_roles["group_id"]
    payload = {
        "target_uid": test_user["uid"],
        "target_group_id": group_id,
        "role_payload": "admin",
    }

    response = client.post("/role/revoke", json=payload, headers=admin_auth_headers)
    assert response.status_code == 404  # Not Found
