import pytest
from fastapi.testclient import TestClient
from supabase import Client
from datetime import datetime, timedelta


def test_daily_checkin(
    client: TestClient, auth_headers: dict, test_user: dict, db_client: Client
):
    """
    Test POST /daily_checkin/
    """
    # Clean up any check-ins for today for the test user
    today_str = datetime.utcnow().strftime("%Y-%m-%d")
    db_client.table("daily_checkin_db").delete().eq("uid", test_user["uid"]).gte(
        "created_at", today_str
    ).execute()

    # Set initial balance
    db_client.table("user_info").update({"balance": 50}).eq(
        "uid", test_user["uid"]
    ).execute()

    response = client.post("/daily_checkin/", headers=auth_headers)

    assert response.status_code == 200
    json_response = response.json()
    assert json_response["balance"] == 150
    assert len(json_response["this_month_checkin"]) >= 1
    assert "txid" in json_response["transaction_data"]


def test_daily_checkin_already_checked_in(client: TestClient, auth_headers: dict):
    """
    Test POST /daily_checkin/ when the user has already checked in today.
    """
    # This test assumes the previous test just ran and the user is checked in.
    response = client.post("/daily_checkin/", headers=auth_headers)

    assert response.status_code == 409  # Conflict
    assert response.json()["detail"] == "Already checked in today"


def test_get_daily_checkin_info(client: TestClient, auth_headers: dict):
    """
    Test GET /daily_checkin/info
    """
    response = client.get("/daily_checkin/info", headers=auth_headers)

    assert response.status_code == 200
    json_response = response.json()
    assert json_response["today_already_checkedin"] == True
    assert json_response["today_checkin_at"] is not None
    assert len(json_response["this_month_checkin"]) >= 1


def test_get_daily_checkin_info_for_user_admin(
    client: TestClient, admin_auth_headers: dict, test_user: dict
):
    """
    Test GET /daily_checkin/info/{uid} as an admin.
    """
    test_user_uid = test_user["uid"]
    response = client.get(
        f"/daily_checkin/info/{test_user_uid}", headers=admin_auth_headers
    )

    assert response.status_code == 200
    json_response = response.json()
    assert json_response["uid"] == test_user_uid
    assert json_response["today_already_checkedin"] == True


def test_get_daily_checkin_info_for_user_non_admin_fail(
    client: TestClient, auth_headers: dict, admin_user: dict
):
    """
    Test GET /daily_checkin/info/{uid} as a non-admin, which should fail.
    """
    admin_uid = admin_user["uid"]
    response = client.get(f"/daily_checkin/info/{admin_uid}", headers=auth_headers)

    assert response.status_code == 403  # Forbidden
