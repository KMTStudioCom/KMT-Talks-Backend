import pytest
from fastapi.testclient import TestClient
from supabase import Client


@pytest.fixture(scope="module")
def setup_transactions(db_client: Client, test_user, admin_user):
    """
    Set up some transactions for testing.
    """
    tx_data = [
        {
            "txid": "tx_test_1",
            "from": test_user["uid"],
            "to": admin_user["uid"],
            "value": 10,
            "data": {"note": "Test tx 1"},
        },
        {
            "txid": "tx_test_2",
            "from": admin_user["uid"],
            "to": test_user["uid"],
            "value": 5,
            "data": {"note": "Test tx 2"},
        },
    ]
    db_client.table("tx_db").upsert(tx_data, on_conflict="txid").execute()

    yield tx_data

    # Teardown
    db_client.table("tx_db").delete().in_("txid", ["tx_test_1", "tx_test_2"]).execute()


def test_list_transactions_by_uid_me(
    client: TestClient, auth_headers: dict, setup_transactions
):
    """
    Test GET /tx/list/me
    """
    response = client.get("/tx/list/me", headers=auth_headers)
    assert response.status_code == 200
    json_response = response.json()
    assert json_response["count"] >= 2
    assert any(tx["txid"] == "tx_test_1" for tx in json_response["data"])
    assert any(tx["txid"] == "tx_test_2" for tx in json_response["data"])


def test_list_transactions_by_uid_admin(
    client: TestClient, admin_auth_headers: dict, setup_transactions, test_user
):
    """
    Test GET /tx/list/{uid} as an admin.
    """
    test_user_uid = test_user["uid"]
    response = client.get(f"/tx/list/{test_user_uid}", headers=admin_auth_headers)
    assert response.status_code == 200
    json_response = response.json()
    assert json_response["count"] >= 2


def test_list_transactions_by_uid_non_admin_fail(
    client: TestClient, auth_headers: dict, admin_user
):
    """
    Test GET /tx/list/{uid} as a non-admin for another user.
    """
    admin_uid = admin_user["uid"]
    response = client.get(f"/tx/list/{admin_uid}", headers=auth_headers)
    assert response.status_code == 403  # Forbidden


def test_get_transaction_by_id(
    client: TestClient, auth_headers: dict, setup_transactions
):
    """
    Test GET /tx/id/{txid}
    """
    txid = setup_transactions[0]["txid"]
    response = client.get(f"/tx/id/{txid}", headers=auth_headers)
    assert response.status_code == 200
    json_response = response.json()
    assert json_response["txid"] == txid
    assert json_response["value"] == 10


def test_get_transaction_by_id_not_participant(
    client: TestClient, auth_headers: dict, db_client: Client
):
    """
    Test GET /tx/id/{txid} for a transaction the user is not part of.
    """
    # Create a transaction between two other users
    other_user_1 = "b1b1b1b1-b1b1-b1b1-b1b1-b1b1b1b1b1b1"
    other_user_2 = "c1c1c1c1-c1c1-c1c1-c1c1-c1c1c1c1c1c1"
    tx_other = {
        "txid": "tx_other",
        "from": other_user_1,
        "to": other_user_2,
        "value": 1,
    }
    db_client.table("tx_db").upsert(tx_other, on_conflict="txid").execute()

    response = client.get("/tx/id/tx_other", headers=auth_headers)
    assert response.status_code == 403  # Forbidden

    # Clean up
    db_client.table("tx_db").delete().eq("txid", "tx_other").execute()
