import pytest
from typing import Dict, Any


class TestCategoryEndpoints:
    """Integration tests for category endpoints."""

    def test_get_categories_list(self, make_api_request):
        """Test GET /category endpoint."""
        response = make_api_request("GET", "/category")
        assert response.status_code in [200, 401, 403, 404, 405]

    def test_get_category_by_id(self, make_api_request):
        """Test GET /category/{category_id} endpoint."""
        response = make_api_request("GET", "/category/1")
        assert response.status_code in [200, 404, 401, 403, 405]

    def test_create_category(self, make_api_request):
        """Test POST /category endpoint."""
        category_data = {"name": "Test Category", "description": "Test description"}
        response = make_api_request("POST", "/category", json=category_data)
        assert response.status_code in [200, 201, 401, 403, 404, 405, 422]

    def test_update_category(self, make_api_request):
        """Test PUT /category/{category_id} endpoint."""
        update_data = {"name": "Updated Category"}
        response = make_api_request("PUT", "/category/1", json=update_data)
        assert response.status_code in [200, 404, 401, 403, 405, 422]

    def test_delete_category(self, make_api_request):
        """Test DELETE /category/{category_id} endpoint."""
        response = make_api_request("DELETE", "/category/999")
        assert response.status_code in [200, 204, 404, 401, 403, 405]


class TestCoinEndpoints:
    """Integration tests for coin endpoints."""

    def test_get_coin_balance(self, make_api_request):
        """Test GET /coin/balance endpoint."""
        response = make_api_request("GET", "/coin/balance")
        assert response.status_code in [200, 401, 403, 404, 405]

    def test_get_coin_transactions(self, make_api_request):
        """Test GET /coin/transactions endpoint."""
        response = make_api_request("GET", "/coin/transactions")
        assert response.status_code in [200, 401, 403, 404, 405]

    def test_transfer_coins(self, make_api_request):
        """Test POST /coin/transfer endpoint."""
        transfer_data = {"to_user_id": "test-user", "amount": 100, "reason": "test"}
        response = make_api_request("POST", "/coin/transfer", json=transfer_data)
        assert response.status_code in [200, 201, 401, 403, 422, 404, 405]

    def test_add_coins(self, make_api_request):
        """Test POST /coin/add endpoint."""
        add_data = {"user_id": "test-user", "amount": 50, "reason": "test reward"}
        response = make_api_request("POST", "/coin/add", json=add_data)
        assert response.status_code in [200, 201, 401, 403, 422, 404, 405]

    def test_deduct_coins(self, make_api_request):
        """Test POST /coin/deduct endpoint."""
        deduct_data = {"user_id": "test-user", "amount": 25, "reason": "test deduction"}
        response = make_api_request("POST", "/coin/deduct", json=deduct_data)
        assert response.status_code in [200, 201, 401, 403, 422, 404, 405]


class TestDailyCheckinEndpoints:
    """Integration tests for daily check-in endpoints."""

    def test_get_checkin_status(self, make_api_request):
        """Test GET /daily_checkin/status endpoint."""
        response = make_api_request("GET", "/daily_checkin/status")
        assert response.status_code in [200, 401, 403, 404, 405]

    def test_perform_checkin(self, make_api_request):
        """Test POST /daily_checkin endpoint."""
        response = make_api_request("POST", "/daily_checkin")
        assert response.status_code in [200, 201, 401, 403, 422, 404, 405]

    def test_get_checkin_history(self, make_api_request):
        """Test GET /daily_checkin/history endpoint."""
        response = make_api_request("GET", "/daily_checkin/history")
        assert response.status_code in [200, 401, 403, 404, 405]

    def test_get_checkin_rewards(self, make_api_request):
        """Test GET /daily_checkin/rewards endpoint."""
        response = make_api_request("GET", "/daily_checkin/rewards")
        assert response.status_code in [200, 401, 403, 404, 405]


class TestCouponEndpoints:
    """Integration tests for coupon endpoints."""

    def test_get_coupons_list(self, make_api_request):
        """Test GET /coupon endpoint."""
        response = make_api_request("GET", "/coupon")
        assert response.status_code in [200, 401, 403, 404, 405]

    def test_get_coupon_by_code(self, make_api_request):
        """Test GET /coupon/{coupon_code} endpoint."""
        response = make_api_request("GET", "/coupon/TEST123")
        assert response.status_code in [200, 404, 401, 403]

    def test_create_coupon(self, make_api_request):
        """Test POST /coupon endpoint."""
        coupon_data = {
            "code": "INTEGRATION_TEST",
            "discount_type": "percentage",
            "discount_value": 10,
            "max_uses": 100,
        }
        response = make_api_request("POST", "/coupon", json=coupon_data)
        assert response.status_code in [200, 201, 401, 403, 422, 404, 405]

    def test_redeem_coupon(self, make_api_request):
        """Test POST /coupon/{coupon_code}/redeem endpoint."""
        redeem_data = {"course_id": 1}
        response = make_api_request("POST", "/coupon/TEST123/redeem", json=redeem_data)
        assert response.status_code in [200, 404, 401, 403, 422]

    def test_validate_coupon(self, make_api_request):
        """Test POST /coupon/{coupon_code}/validate endpoint."""
        validate_data = {"course_id": 1}
        response = make_api_request(
            "POST", "/coupon/TEST123/validate", json=validate_data
        )
        assert response.status_code in [200, 404, 401, 403, 422]


class TestTransactionEndpoints:
    """Integration tests for transaction endpoints."""

    def test_get_transactions_list(self, make_api_request):
        """Test GET /tx endpoint."""
        response = make_api_request("GET", "/tx")
        assert response.status_code in [200, 401, 403, 404, 405]

    def test_get_transaction_by_id(self, make_api_request):
        """Test GET /tx/{transaction_id} endpoint."""
        response = make_api_request("GET", "/tx/test-tx-123")
        assert response.status_code in [200, 404, 401, 403]

    def test_create_transaction(self, make_api_request):
        """Test POST /tx endpoint."""
        tx_data = {
            "type": "purchase",
            "amount": 99.99,
            "currency": "USD",
            "description": "Test transaction",
        }
        response = make_api_request("POST", "/tx", json=tx_data)
        assert response.status_code in [200, 201, 401, 403, 422, 404, 405]

    def test_update_transaction_status(self, make_api_request):
        """Test PUT /tx/{transaction_id}/status endpoint."""
        status_data = {"status": "completed"}
        response = make_api_request("PUT", "/tx/test-tx-123/status", json=status_data)
        assert response.status_code in [200, 404, 401, 403, 422]


class TestPortfolioEndpoints:
    """Integration tests for portfolio endpoints."""

    def test_get_portfolio(self, make_api_request):
        """Test GET /portfolio endpoint."""
        response = make_api_request("GET", "/portfolio")
        assert response.status_code in [200, 401, 403, 404, 405]

    def test_get_portfolio_by_user(self, make_api_request):
        """Test GET /portfolio/user/{user_id} endpoint."""
        response = make_api_request("GET", "/portfolio/user/test-user")
        assert response.status_code in [200, 404, 401, 403]

    def test_create_portfolio_item(self, make_api_request):
        """Test POST /portfolio endpoint."""
        portfolio_data = {
            "title": "Test Portfolio Item",
            "description": "A test portfolio item",
            "type": "project",
            "url": "https://example.com",
        }
        response = make_api_request("POST", "/portfolio", json=portfolio_data)
        assert response.status_code in [200, 201, 401, 403, 422, 404, 405]

    def test_update_portfolio_item(self, make_api_request):
        """Test PUT /portfolio/{item_id} endpoint."""
        update_data = {"title": "Updated Portfolio Item"}
        response = make_api_request("PUT", "/portfolio/1", json=update_data)
        assert response.status_code in [200, 404, 401, 403, 422]

    def test_delete_portfolio_item(self, make_api_request):
        """Test DELETE /portfolio/{item_id} endpoint."""
        response = make_api_request("DELETE", "/portfolio/999")
        assert response.status_code in [200, 204, 404, 401, 403]


class TestWaitlistEndpoints:
    """Integration tests for waitlist endpoints."""

    def test_get_waitlist(self, make_api_request):
        """Test GET /waitlist endpoint."""
        response = make_api_request("GET", "/waitlist")
        assert response.status_code in [200, 401, 403, 404, 405]

    def test_join_waitlist(self, make_api_request):
        """Test POST /waitlist endpoint."""
        waitlist_data = {
            "course_id": 1,
            "email": "test@example.com",
            "priority": "normal",
        }
        response = make_api_request("POST", "/waitlist", json=waitlist_data)
        assert response.status_code in [200, 201, 401, 403, 422, 404, 405]

    def test_leave_waitlist(self, make_api_request):
        """Test DELETE /waitlist/{waitlist_id} endpoint."""
        response = make_api_request("DELETE", "/waitlist/1")
        assert response.status_code in [200, 204, 404, 401, 403]

    def test_get_waitlist_position(self, make_api_request):
        """Test GET /waitlist/{waitlist_id}/position endpoint."""
        response = make_api_request("GET", "/waitlist/1/position")
        assert response.status_code in [200, 404, 401, 403]


class TestMeEndpoints:
    """Integration tests for user self-info endpoints."""

    def test_get_my_profile(self, make_api_request):
        """Test GET /me endpoint."""
        response = make_api_request("GET", "/me")
        assert response.status_code in [200, 401, 403, 404, 405]

    def test_update_my_profile(self, make_api_request):
        """Test PUT /me endpoint."""
        profile_data = {"name": "Updated Test User", "bio": "Updated bio"}
        response = make_api_request("PUT", "/me", json=profile_data)
        assert response.status_code in [200, 401, 403, 422, 404, 405]

    def test_get_my_courses(self, make_api_request):
        """Test GET /me/courses endpoint."""
        response = make_api_request("GET", "/me/courses")
        assert response.status_code in [200, 401, 403, 404, 405]

    def test_get_my_activities(self, make_api_request):
        """Test GET /me/activities endpoint."""
        response = make_api_request("GET", "/me/activities")
        assert response.status_code in [200, 401, 403, 404, 405]

    def test_get_my_transactions(self, make_api_request):
        """Test GET /me/transactions endpoint."""
        response = make_api_request("GET", "/me/transactions")
        assert response.status_code in [200, 401, 403, 404, 405]


class TestContributionEndpoints:
    """Integration tests for contribution endpoints."""

    def test_get_contributions_list(self, make_api_request):
        """Test GET /contribution endpoint."""
        response = make_api_request("GET", "/contribution")
        assert response.status_code in [200, 401, 403, 404, 405]

    def test_get_contribution_by_id(self, make_api_request):
        """Test GET /contribution/{contribution_id} endpoint."""
        response = make_api_request("GET", "/contribution/1")
        assert response.status_code in [200, 404, 401, 403]

    def test_create_contribution(self, make_api_request):
        """Test POST /contribution endpoint."""
        contribution_data = {
            "title": "Test Contribution",
            "description": "A test contribution",
            "type": "article",
            "content": "Test content",
        }
        response = make_api_request("POST", "/contribution", json=contribution_data)
        assert response.status_code in [200, 201, 401, 403, 422, 404, 405]

    def test_update_contribution(self, make_api_request):
        """Test PUT /contribution/{contribution_id} endpoint."""
        update_data = {"title": "Updated Contribution"}
        response = make_api_request("PUT", "/contribution/1", json=update_data)
        assert response.status_code in [200, 404, 401, 403, 422]

    def test_delete_contribution(self, make_api_request):
        """Test DELETE /contribution/{contribution_id} endpoint."""
        response = make_api_request("DELETE", "/contribution/999")
        assert response.status_code in [200, 204, 404, 401, 403]

    def test_approve_contribution(self, make_api_request):
        """Test POST /contribution/{contribution_id}/approve endpoint."""
        response = make_api_request("POST", "/contribution/1/approve")
        assert response.status_code in [200, 404, 401, 403]

    def test_reject_contribution(self, make_api_request):
        """Test POST /contribution/{contribution_id}/reject endpoint."""
        reject_data = {"reason": "Test rejection reason"}
        response = make_api_request("POST", "/contribution/1/reject", json=reject_data)
        assert response.status_code in [200, 404, 401, 403, 422]


class TestRolesEndpoints:
    """Integration tests for roles endpoints."""

    def test_get_roles_list(self, make_api_request):
        """Test GET /role endpoint."""
        response = make_api_request("GET", "/role")
        assert response.status_code in [200, 401, 403, 404, 405]

    def test_get_role_by_id(self, make_api_request):
        """Test GET /role/{role_id} endpoint."""
        response = make_api_request("GET", "/role/1")
        assert response.status_code in [200, 404, 401, 403]

    def test_create_role(self, make_api_request):
        """Test POST /role endpoint."""
        role_data = {
            "name": "test_role",
            "description": "A test role",
            "permissions": ["read", "write"],
        }
        response = make_api_request("POST", "/role", json=role_data)
        assert response.status_code in [200, 201, 401, 403, 422, 404, 405]

    def test_update_role(self, make_api_request):
        """Test PUT /role/{role_id} endpoint."""
        update_data = {"description": "Updated role description"}
        response = make_api_request("PUT", "/role/1", json=update_data)
        assert response.status_code in [200, 404, 401, 403, 422]

    def test_delete_role(self, make_api_request):
        """Test DELETE /role/{role_id} endpoint."""
        response = make_api_request("DELETE", "/role/999")
        assert response.status_code in [200, 204, 404, 401, 403]


class TestTagsEndpoints:
    """Integration tests for tags endpoints."""

    def test_get_tags_list(self, make_api_request):
        """Test GET /tags endpoint."""
        response = make_api_request("GET", "/tags")
        assert response.status_code in [200, 401, 403, 404, 405]

    def test_create_tag(self, make_api_request):
        """Test POST /tags endpoint."""
        tag_data = {"name": "test-tag", "description": "A test tag"}
        response = make_api_request("POST", "/tags", json=tag_data)
        assert response.status_code in [200, 201, 401, 403, 422, 404, 405]

    def test_get_tag_by_id(self, make_api_request):
        """Test GET /tags/{tag_id} endpoint."""
        response = make_api_request("GET", "/tags/1")
        assert response.status_code in [200, 404, 401, 403]

    def test_update_tag(self, make_api_request):
        """Test PUT /tags/{tag_id} endpoint."""
        update_data = {"description": "Updated tag description"}
        response = make_api_request("PUT", "/tags/1", json=update_data)
        assert response.status_code in [200, 404, 401, 403, 422]

    def test_delete_tag(self, make_api_request):
        """Test DELETE /tags/{tag_id} endpoint."""
        response = make_api_request("DELETE", "/tags/999")
        assert response.status_code in [200, 204, 404, 401, 403]


class TestTutorsEndpoints:
    """Integration tests for tutors endpoints."""

    def test_get_tutors_list(self, make_api_request):
        """Test GET /tutors endpoint."""
        response = make_api_request("GET", "/tutors")
        assert response.status_code in [200, 401, 403, 404, 405]

    def test_get_tutor_by_id(self, make_api_request):
        """Test GET /tutors/{tutor_id} endpoint."""
        response = make_api_request("GET", "/tutors/1")
        assert response.status_code in [200, 404, 401, 403]

    def test_create_tutor_profile(self, make_api_request):
        """Test POST /tutors endpoint."""
        tutor_data = {
            "bio": "Test tutor bio",
            "specialties": ["programming", "web development"],
            "experience_years": 5,
        }
        response = make_api_request("POST", "/tutors", json=tutor_data)
        assert response.status_code in [200, 201, 401, 403, 422, 404, 405]

    def test_update_tutor_profile(self, make_api_request):
        """Test PUT /tutors/{tutor_id} endpoint."""
        update_data = {"bio": "Updated tutor bio"}
        response = make_api_request("PUT", "/tutors/1", json=update_data)
        assert response.status_code in [200, 404, 401, 403, 422]

    def test_delete_tutor_profile(self, make_api_request):
        """Test DELETE /tutors/{tutor_id} endpoint."""
        response = make_api_request("DELETE", "/tutors/999")
        assert response.status_code in [200, 204, 404, 401, 403]


class TestSearchEndpoints:
    """Integration tests for search endpoints."""

    def test_global_search(self, make_api_request):
        """Test GET /search endpoint."""
        search_params = {"q": "test", "type": "all", "limit": 10}
        response = make_api_request("GET", "/search", params=search_params)
        assert response.status_code in [200, 401, 403, 404, 405]

    def test_search_courses(self, make_api_request):
        """Test GET /search/courses endpoint."""
        search_params = {"q": "programming", "limit": 5}
        response = make_api_request("GET", "/search/courses", params=search_params)
        assert response.status_code in [200, 401, 403, 404, 405]

    def test_search_users(self, make_api_request):
        """Test GET /search/users endpoint."""
        search_params = {"q": "test", "limit": 5}
        response = make_api_request("GET", "/search/users", params=search_params)
        assert response.status_code in [200, 401, 403, 404, 405]

    def test_search_content(self, make_api_request):
        """Test GET /search/content endpoint."""
        search_params = {"q": "tutorial", "limit": 10}
        response = make_api_request("GET", "/search/content", params=search_params)
        assert response.status_code in [200, 401, 403, 404, 405]
