import pytest
from fastapi.testclient import TestClient
from supabase import Client
from uuid import UUID


def test_get_user_balance_me(
    client: TestClient, auth_headers: dict, test_user: dict, db_client: Client
):
    """
    Test GET /coin/balance/me
    """
    # Ensure user has a balance
    db_client.table("user_info").update({"balance": 100}).eq(
        "uid", test_user["uid"]
    ).execute()

    response = client.get("/coin/balance/me", headers=auth_headers)

    assert response.status_code == 200
    json_response = response.json()
    assert json_response["uid"] == test_user["uid"]
    assert json_response["balance"] == 100


def test_get_user_balance_by_uid_admin(
    client: TestClient, admin_auth_headers: dict, test_user: dict, db_client: Client
):
    """
    Test GET /coin/balance/{uid} as an admin.
    """
    # Ensure user has a balance
    db_client.table("user_info").update({"balance": 150}).eq(
        "uid", test_user["uid"]
    ).execute()

    test_user_uid = test_user["uid"]
    response = client.get(f"/coin/balance/{test_user_uid}", headers=admin_auth_headers)

    assert response.status_code == 200
    json_response = response.json()
    assert json_response["uid"] == test_user["uid"]
    assert json_response["balance"] == 150


def test_get_user_balance_by_uid_non_admin_fail(
    client: TestClient, auth_headers: dict, admin_user: dict
):
    """
    Test GET /coin/balance/{uid} as a non-admin, which should fail.
    """
    admin_user_uid = admin_user["uid"]
    response = client.get(f"/coin/balance/{admin_user_uid}", headers=auth_headers)

    assert response.status_code == 403  # Forbidden


def test_get_user_balance_not_found(client: TestClient, admin_auth_headers: dict):
    """
    Test GET /coin/balance/{uid} for a user that does not exist.
    """
    non_existent_uid = "00000000-0000-0000-0000-000000000000"
    response = client.get(
        f"/coin/balance/{non_existent_uid}", headers=admin_auth_headers
    )

    assert response.status_code == 404  # Not Found
