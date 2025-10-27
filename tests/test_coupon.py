import pytest
from fastapi.testclient import TestClient
from supabase import Client
from datetime import datetime, timedelta, timezone


@pytest.fixture(scope="module")
def setup_coupons(db_client: Client, admin_user):
    """
    Set up some coupons for testing.
    """
    now = datetime.now(timezone.utc)
    coupons_data = [
        {
            "coupon_code": "TEST20",
            "name": "20% Off",
            "coupon_type": "percentage",
            "amount": 20,
            "created_by": admin_user["uid"],
            "valid_from": (now - timedelta(days=1)).isoformat(),
            "valid_until": (now + timedelta(days=30)).isoformat(),
        },
        {
            "coupon_code": "EXPIRED",
            "name": "Expired Coupon",
            "coupon_type": "fixed",
            "amount": 10,
            "created_by": admin_user["uid"],
            "valid_from": (now - timedelta(days=30)).isoformat(),
            "valid_until": (now - timedelta(days=1)).isoformat(),
        },
        {
            "coupon_code": "INACTIVE",
            "name": "Inactive Coupon",
            "coupon_type": "fixed",
            "amount": 5,
            "is_active": False,
            "created_by": admin_user["uid"],
            "valid_from": (now - timedelta(days=1)).isoformat(),
            "valid_until": (now + timedelta(days=30)).isoformat(),
        },
    ]

    db_client.table("coupon_db").upsert(
        coupons_data, on_conflict="coupon_code"
    ).execute()

    yield coupons_data

    # Teardown
    coupon_codes = [c["coupon_code"] for c in coupons_data]
    db_client.table("coupon_db").delete().in_("coupon_code", coupon_codes).execute()


def test_get_coupon_info(client: TestClient, auth_headers: dict, setup_coupons):
    """
    Test GET /coupon/{code}
    """
    response = client.get("/coupon/TEST20", headers=auth_headers)
    assert response.status_code == 200
    json_response = response.json()
    assert json_response["name"] == "20% Off"

    response_not_found = client.get("/coupon/NONEXISTENT", headers=auth_headers)
    assert response_not_found.status_code == 200  # Returns empty response for not found
    assert response_not_found.json() == {}


def test_create_coupon(
    client: TestClient, admin_auth_headers: dict, db_client: Client, admin_user
):
    """
    Test POST /coupon/
    """
    now = datetime.now(timezone.utc)
    payload = {
        "coupon_code": "NEWCOUPON",
        "name": "A New Coupon",
        "description": "For testing creation",
        "coupon_type": "full_order",
        "amount": 1,
        "max_usage": 100,
        "per_user_limit": 1,
        "valid_from": now.isoformat(),
        "valid_until": (now + timedelta(days=60)).isoformat(),
    }

    # Clean up before test
    db_client.table("coupon_db").delete().eq("coupon_code", "NEWCOUPON").execute()

    response = client.post("/coupon/", json=payload, headers=admin_auth_headers)

    assert response.status_code == 200
    json_response = response.json()
    assert json_response["coupon_code"] == "NEWCOUPON"
    assert json_response["created_by"] == admin_user["uid"]

    # Test creating a duplicate
    response_fail = client.post("/coupon/", json=payload, headers=admin_auth_headers)
    assert response_fail.status_code == 409  # Conflict

    # Clean up after test
    db_client.table("coupon_db").delete().eq("coupon_code", "NEWCOUPON").execute()


def test_get_all_coupons(client: TestClient, admin_auth_headers: dict, setup_coupons):
    """
    Test GET /coupon/
    """
    response = client.get("/coupon/", headers=admin_auth_headers)
    assert response.status_code == 200
    json_response = response.json()
    assert json_response["count"] >= 3
    assert any(c["coupon_code"] == "TEST20" for c in json_response["data"])


def test_update_coupon(client: TestClient, admin_auth_headers: dict, setup_coupons):
    """
    Test POST /coupon/update/{code}
    """
    payload = {"name": "Updated 20% Off", "max_usage": 50}
    response = client.post(
        "/coupon/update/TEST20", json=payload, headers=admin_auth_headers
    )

    assert response.status_code == 200
    json_response = response.json()
    assert json_response["name"] == "Updated 20% Off"
    assert json_response["max_usage"] == 50


def test_disable_coupon(client: TestClient, admin_auth_headers: dict, setup_coupons):
    """
    Test POST /coupon/disable/{code}
    """
    response = client.post("/coupon/disable/TEST20", headers=admin_auth_headers)

    assert response.status_code == 200
    json_response = response.json()
    assert json_response["success"] == True
    assert json_response["coupon_code"] == "TEST20"

    # Verify it's disabled
    get_response = client.get("/coupon/TEST20", headers=admin_auth_headers)
    assert get_response.json()["is_active"] == False

    # Test disabling an already disabled coupon
    response_fail = client.post("/coupon/disable/TEST20", headers=admin_auth_headers)
    assert response_fail.status_code == 409  # Conflict
