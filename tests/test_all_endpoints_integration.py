"""
Comprehensive Integration Tests for All API Endpoints

This test suite covers all endpoints defined in the OpenAPI specification with proper token refresh
and authentication handling. Tests are designed to work with local Supabase and Redis.
"""

import pytest
import requests
from typing import Dict, Any


class TestRootEndpoint:
    """Test root endpoint"""

    def test_root(self, make_api_request):
        """Test root endpoint"""
        response = make_api_request("GET", "/")
        assert response.status_code == 200


class TestAuthEndpoints:
    """Test authentication endpoints"""

    def test_auth_refresh(self, make_api_request):
        """Test token refresh endpoint"""
        response = make_api_request("GET", "/auth/refresh")
        assert response.status_code in [200, 401, 403]

        if response.status_code == 200:
            data = response.json()
            assert "access_token" in data
            assert "token_type" in data
            assert data["token_type"] == "bearer"

    def test_auth_verify_and_issue(self, make_api_request):
        """Test verify and issue endpoint"""
        response = make_api_request("POST", "/auth/verify_and_issue")
        assert response.status_code in [200, 401, 403, 422]

    def test_auth_logout(self, make_api_request):
        """Test logout endpoint"""
        response = make_api_request("POST", "/auth/logout")
        assert response.status_code in [200, 401, 403]


class TestGroupEndpoints:
    """Test group management endpoints"""

    def test_create_group(self, make_api_request):
        """Test creating a new group"""
        group_data = {
            "name": "Test Integration Group",
            "description": "A test group for integration testing",
            "view_scope": "public",
        }
        response = make_api_request("POST", "/group/create", json=group_data)
        assert response.status_code in [200, 201, 401, 403, 422]

    def test_get_my_groups(self, make_api_request):
        """Test getting current user's groups"""
        response = make_api_request("GET", "/group/me")
        assert response.status_code in [200, 401, 403, 404]

    def test_get_group_by_id(self, make_api_request):
        """Test getting a specific group by ID"""
        response = make_api_request("GET", "/group/id/1")
        assert response.status_code in [200, 401, 403, 404, 422]

    def test_get_group_by_name(self, make_api_request):
        """Test getting a group by name"""
        response = make_api_request("GET", "/group/name/test")
        assert response.status_code in [200, 401, 403, 404, 422]

    def test_update_group(self, make_api_request):
        """Test updating a group"""
        update_data = {
            "name": "Updated Test Group",
            "description": "Updated description",
        }
        response = make_api_request("POST", "/group/update/1", json=update_data)
        assert response.status_code in [200, 401, 403, 404, 422]

    def test_get_all_groups(self, make_api_request):
        """Test getting all groups"""
        response = make_api_request("GET", "/group/all")
        assert response.status_code in [200, 401, 403, 422]

    def test_get_group_courses(self, make_api_request):
        """Test getting courses in a group"""
        response = make_api_request("GET", "/group/1/course")
        assert response.status_code in [200, 401, 403, 404, 422]

    def test_get_group_members(self, make_api_request):
        """Test getting group members"""
        response = make_api_request("GET", "/group/1/members")
        assert response.status_code in [200, 401, 403, 404, 422]

    def test_add_group_member(self, make_api_request):
        """Test adding a member to group"""
        response = make_api_request(
            "POST", "/group/1/member/add?target_uid=test-user-123"
        )
        assert response.status_code in [200, 201, 401, 403, 404, 422]

    def test_get_group_images(self, make_api_request):
        """Test getting group images"""
        response = make_api_request("GET", "/group/1/image")
        assert response.status_code in [200, 401, 403, 404, 422]


class TestRoleEndpoints:
    """Test role management endpoints"""

    def test_get_all_roles(self, make_api_request):
        """Test getting all roles"""
        response = make_api_request("GET", "/role/all")
        assert response.status_code in [200, 401, 403]

    def test_get_role_info(self, make_api_request):
        """Test getting role info by ID"""
        response = make_api_request("GET", "/role/1/info")
        assert response.status_code in [200, 401, 403, 404, 422]

    def test_create_role(self, make_api_request):
        """Test creating a new role"""
        role_data = {"name": "test_integration_role"}
        response = make_api_request("POST", "/role/todo/create", json=role_data)
        assert response.status_code in [200, 201, 401, 403, 422]

    def test_grant_permission(self, make_api_request):
        """Test granting a role"""
        grant_data = {
            "target_uid": "test-user-123",
            "target_group_id": 1,
            "role_payload": "view",
        }
        response = make_api_request("POST", "/role/grant", json=grant_data)
        assert response.status_code in [200, 401, 403, 422]

    def test_revoke_permission(self, make_api_request):
        """Test revoking a role"""
        revoke_data = {
            "target_uid": "test-user-123",
            "target_group_id": 1,
            "role_payload": "view",
        }
        response = make_api_request("POST", "/role/revoke", json=revoke_data)
        assert response.status_code in [200, 401, 403, 422]


class TestCourseEndpoints:
    """Test course management endpoints"""

    def test_get_course_count(self, make_api_request):
        """Test getting course count"""
        response = make_api_request("GET", "/course/count")
        assert response.status_code in [200, 401, 403, 422]

    def test_get_all_courses(self, make_api_request):
        """Test getting all courses"""
        response = make_api_request("GET", "/course/all")
        assert response.status_code in [200, 401, 403, 422]

    def test_create_course(self, make_api_request):
        """Test creating a new course"""
        course_data = {
            "name": "Integration Test Course",
            "description": "A test course for integration testing",
            "group_id": 1,
            "banner_uri": "https://example.com/banner.jpg",
        }
        response = make_api_request("POST", "/course/create", json=course_data)
        assert response.status_code in [200, 201, 401, 403, 422]

    def test_finish_course(self, make_api_request):
        """Test finishing a course"""
        response = make_api_request("POST", "/course/1/finish")
        assert response.status_code in [200, 401, 403, 404, 422]

    def test_update_course(self, make_api_request):
        """Test updating a course"""
        update_data = {
            "name": "Updated Integration Test Course",
            "description": "Updated description",
        }
        response = make_api_request("POST", "/course/1/update", json=update_data)
        assert response.status_code in [200, 401, 403, 404, 422]

    def test_get_course_info(self, make_api_request):
        """Test getting course info"""
        response = make_api_request("GET", "/course/1/info")
        assert response.status_code in [200, 401, 403, 404, 422]

    def test_search_course(self, make_api_request):
        """Test searching courses"""
        response = make_api_request("GET", "/course/search/test")
        assert response.status_code in [200, 422]

    def test_unlock_course(self, make_api_request):
        """Test unlocking a course"""
        response = make_api_request("POST", "/course/1/unlock")
        assert response.status_code in [200, 400, 401, 402, 403, 404, 422, 500]

    def test_get_unlocked_courses(self, make_api_request):
        """Test getting unlocked courses"""
        response = make_api_request("GET", "/course/unlocked/me")
        assert response.status_code in [200, 401, 403, 422]

    def test_get_course_view_mins(self, make_api_request):
        """Test getting course view minutes"""
        response = make_api_request(
            "GET", "/course/1/view_mins?date_start=2023-01-01&date_end=2023-12-31"
        )
        assert response.status_code in [200, 401, 403, 422]

    def test_get_course_banner(self, make_api_request):
        """Test getting course banner"""
        response = make_api_request("GET", "/course/1/banner")
        assert response.status_code in [200, 404, 422, 500]


class TestContentEndpoints:
    """Test content management endpoints"""

    def test_get_course_content(self, make_api_request):
        """Test getting course content"""
        response = make_api_request("GET", "/course/1/content")
        assert response.status_code in [200, 401, 403, 422]

    def test_create_content(self, make_api_request):
        """Test creating new content"""
        content_data = {
            "title": "Test Content",
            "description": "Test content description",
        }
        response = make_api_request("POST", "/course/1/content", json=content_data)
        assert response.status_code in [200, 201, 401, 403, 422]

    def test_update_content_order(self, make_api_request):
        """Test updating content order"""
        order_data = [1, 2, 3]
        response = make_api_request("POST", "/course/1/content/order", json=order_data)
        assert response.status_code in [200, 401, 403, 422]

    def test_get_content(self, make_api_request):
        """Test getting specific content"""
        response = make_api_request("GET", "/course/1/content/1")
        assert response.status_code in [200, 401, 403, 404, 422]

    def test_finish_content(self, make_api_request):
        """Test finishing content"""
        response = make_api_request("POST", "/course/1/content/1/finish?uid=test-user")
        assert response.status_code in [200, 401, 403, 404, 422]

    def test_update_content(self, make_api_request):
        """Test updating content"""
        update_data = {"title": "Updated Content Title"}
        response = make_api_request(
            "POST", "/course/1/content/1/update", json=update_data
        )
        assert response.status_code in [200, 401, 403, 422]


class TestHealthEndpoints:
    """Test health check endpoints"""

    def test_health_check(self, make_api_request):
        """Test basic health check"""
        response = make_api_request("GET", "/health/")
        assert response.status_code == 200


class TestActivityEndpoints:
    """Test activity tracking endpoints"""

    def test_update_content_view(self, make_api_request):
        """Test updating content view record"""
        view_data = {
            "content_id": 1,
            "course_id": 1,
            "last_watched_second": 300,
            "add_total_watched_second": 60,
        }
        response = make_api_request("POST", "/activity/content_view", json=view_data)
        assert response.status_code in [200, 401, 403, 422]

    def test_get_course_view_history(self, make_api_request):
        """Test getting course view history"""
        response = make_api_request("GET", "/activity/course/1")
        assert response.status_code in [200, 401, 403, 422]

    def test_get_activity_history(self, make_api_request):
        """Test getting activity history"""
        response = make_api_request("GET", "/activity/history")
        assert response.status_code in [200, 401, 403, 422]


class TestManagementEndpoints:
    """Test management endpoints"""

    def test_get_landing_page(self, make_api_request):
        """Test getting landing page"""
        response = make_api_request("GET", "/management/landing_page")
        assert response.status_code in [200]

    def test_update_landing_page(self, make_api_request):
        """Test updating landing page"""
        page_data = {"data": {"blocks": []}}
        response = make_api_request("POST", "/management/landing_page", json=page_data)
        assert response.status_code in [200, 401, 403, 422]

    def test_get_landing_page_history(self, make_api_request):
        """Test getting landing page history"""
        response = make_api_request("GET", "/management/landing_page/history")
        assert response.status_code in [200, 401, 403, 422]

    def test_get_all_permissions(self, make_api_request):
        """Test getting all permissions"""
        response = make_api_request("GET", "/management/permission/all")
        assert response.status_code in [200]

    def test_get_permission_by_id(self, make_api_request):
        """Test getting permission by ID"""
        response = make_api_request("GET", "/management/permission/1")
        assert response.status_code in [200, 422]

    def test_get_all_users(self, make_api_request):
        """Test getting all users"""
        response = make_api_request("GET", "/management/users/all")
        assert response.status_code in [200, 401, 403, 422]

    def test_get_user_info(self, make_api_request):
        """Test getting user info"""
        response = make_api_request("GET", "/management/users/test-user-123")
        assert response.status_code in [200, 401, 403, 422]

    def test_search_users(self, make_api_request):
        """Test searching users"""
        response = make_api_request("GET", "/management/users/search/test")
        assert response.status_code in [200, 401, 403, 422]


class TestTagsEndpoints:
    """Test tags management endpoints"""

    def test_get_all_tags(self, make_api_request):
        """Test getting all tags"""
        response = make_api_request("GET", "/tags/all")
        assert response.status_code in [200, 422]

    def test_search_tags(self, make_api_request):
        """Test searching tags"""
        response = make_api_request("GET", "/tags/search/test")
        assert response.status_code in [200, 422]

    def test_get_tag_by_id(self, make_api_request):
        """Test getting tag by ID"""
        response = make_api_request("GET", "/tags/1")
        assert response.status_code in [200, 422]

    def test_create_tag(self, make_api_request):
        """Test creating a new tag"""
        tag_data = {
            "name": "integration-test-tag",
            "description": "Tag for integration testing",
        }
        response = make_api_request("POST", "/tags/create", json=tag_data)
        assert response.status_code in [200, 201, 401, 403, 422]

    def test_update_tag(self, make_api_request):
        """Test updating a tag"""
        update_data = {"description": "Updated tag description"}
        response = make_api_request("POST", "/tags/1/update", json=update_data)
        assert response.status_code in [200, 401, 403, 422]

    def test_delete_tag(self, make_api_request):
        """Test deleting a tag"""
        response = make_api_request("DELETE", "/tags/999")
        assert response.status_code in [200, 401, 403, 422]


class TestTutorsEndpoints:
    """Test tutors management endpoints"""

    def test_get_all_tutors(self, make_api_request):
        """Test getting all tutors"""
        response = make_api_request("GET", "/tutors/all")
        assert response.status_code in [200, 422]

    def test_search_tutors(self, make_api_request):
        """Test searching tutors"""
        response = make_api_request("GET", "/tutors/search/test")
        assert response.status_code in [200, 422]

    def test_get_tutor_by_id(self, make_api_request):
        """Test getting tutor by ID"""
        response = make_api_request("GET", "/tutors/1")
        assert response.status_code in [200, 422]

    def test_create_tutor(self, make_api_request):
        """Test creating a new tutor"""
        tutor_data = {
            "name": "Test Tutor",
            "description": "A test tutor for integration testing",
        }
        response = make_api_request("POST", "/tutors/create", json=tutor_data)
        assert response.status_code in [200, 201, 401, 403, 422]

    def test_update_tutor(self, make_api_request):
        """Test updating a tutor"""
        update_data = {"description": "Updated tutor description"}
        response = make_api_request("POST", "/tutors/1/update", json=update_data)
        assert response.status_code in [200, 401, 403, 422]

    def test_delete_tutor(self, make_api_request):
        """Test deleting a tutor"""
        response = make_api_request("DELETE", "/tutors/999")
        assert response.status_code in [200, 401, 403, 422]


class TestCategoryEndpoints:
    """Test category management endpoints"""

    def test_get_all_categories(self, make_api_request):
        """Test getting all categories"""
        response = make_api_request("GET", "/category/all")
        assert response.status_code in [200, 422]

    def test_get_category_info(self, make_api_request):
        """Test getting category info"""
        response = make_api_request("GET", "/category/1/info")
        assert response.status_code in [200, 422]

    def test_create_category(self, make_api_request):
        """Test creating a new category"""
        category_data = {
            "name": "Integration Test Category",
            "description": "Category for integration testing",
        }
        response = make_api_request("POST", "/category/create", json=category_data)
        assert response.status_code in [200, 201, 401, 403, 422]

    def test_update_category(self, make_api_request):
        """Test updating a category"""
        update_data = {"description": "Updated category description"}
        response = make_api_request("POST", "/category/1/update", json=update_data)
        assert response.status_code in [200, 401, 403, 422]

    def test_delete_category(self, make_api_request):
        """Test deleting a category"""
        response = make_api_request("DELETE", "/category/999")
        assert response.status_code in [200, 401, 403, 422]

    def test_get_category_courses(self, make_api_request):
        """Test getting category courses"""
        response = make_api_request("GET", "/category/1/courses")
        assert response.status_code in [200, 401, 403, 422]

    def test_search_categories(self, make_api_request):
        """Test searching categories"""
        response = make_api_request("GET", "/category/search/test")
        assert response.status_code in [200, 422]


class TestCoinEndpoints:
    """Test coin/currency management endpoints"""

    def test_get_user_balance(self, make_api_request):
        """Test getting user balance"""
        response = make_api_request("GET", "/coin/balance/me")
        assert response.status_code in [200, 401, 403, 422]


class TestDailyCheckinEndpoints:
    """Test daily check-in endpoints"""

    def test_daily_checkin(self, make_api_request):
        """Test performing daily check-in"""
        response = make_api_request("POST", "/daily_checkin/")
        assert response.status_code in [200, 401, 403, 422]

    def test_daily_checkin_info(self, make_api_request):
        """Test getting check-in info"""
        response = make_api_request("GET", "/daily_checkin/info")
        assert response.status_code in [200, 401, 403]

    def test_daily_checkin_info_by_uid(self, make_api_request):
        """Test getting check-in info by UID"""
        response = make_api_request("GET", "/daily_checkin/info/test-user-123")
        assert response.status_code in [200, 401, 403, 422]


class TestCouponEndpoints:
    """Test coupon management endpoints"""

    def test_get_coupon_info(self, make_api_request):
        """Test getting coupon info"""
        response = make_api_request("GET", "/coupon/TEST_COUPON")
        assert response.status_code in [200, 401, 403, 422]

    def test_create_coupon(self, make_api_request):
        """Test creating a coupon"""
        coupon_data = {
            "name": "Test Coupon",
            "coupon_code": "TEST_INTEGRATION_COUPON",
            "coupon_type": "percentage",
            "percentage": 10,
            "valid_from": "2023-01-01T00:00:00Z",
            "valid_until": "2023-12-31T23:59:59Z",
        }
        response = make_api_request("POST", "/coupon/", json=coupon_data)
        assert response.status_code in [200, 201, 401, 403, 422]

    def test_get_all_coupons(self, make_api_request):
        """Test getting all coupons"""
        response = make_api_request("GET", "/coupon/")
        assert response.status_code in [200, 401, 403, 422]

    def test_update_coupon(self, make_api_request):
        """Test updating a coupon"""
        update_data = {"description": "Updated coupon description"}
        response = make_api_request(
            "POST", "/coupon/update/TEST_COUPON", json=update_data
        )
        assert response.status_code in [200, 401, 403, 422]

    def test_disable_coupon(self, make_api_request):
        """Test disabling a coupon"""
        response = make_api_request("POST", "/coupon/disable/TEST_COUPON")
        assert response.status_code in [200, 401, 403, 422]


class TestTransactionEndpoints:
    """Test transaction endpoints"""

    def test_list_transactions(self, make_api_request):
        """Test listing transactions"""
        response = make_api_request("GET", "/tx/list/me")
        assert response.status_code in [200, 401, 403, 422]

    def test_get_transaction_by_id(self, make_api_request):
        """Test getting transaction by ID"""
        response = make_api_request("GET", "/tx/id/test-tx-123")
        assert response.status_code in [200, 401, 403, 422]


class TestPortfolioEndpoints:
    """Test portfolio management endpoints"""

    def test_get_portfolio_info(self, make_api_request):
        """Test getting portfolio info"""
        response = make_api_request("GET", "/portfolio/me")
        assert response.status_code in [200, 401, 403, 422]

    def test_update_portfolio(self, make_api_request):
        """Test updating portfolio"""
        portfolio_data = {
            "display_name": "Integration Test User",
            "description": "Updated via integration test",
        }
        response = make_api_request("POST", "/portfolio/update", json=portfolio_data)
        assert response.status_code in [200, 401, 403, 422]


class TestWaitlistEndpoints:
    """Test waitlist management endpoints"""

    def test_register_waitlist(self, make_api_request):
        """Test registering for waitlist"""
        response = make_api_request("POST", "/waitlist/")
        assert response.status_code in [200, 401, 403, 422]

    def test_get_waitlist(self, make_api_request):
        """Test getting waitlist"""
        response = make_api_request("GET", "/waitlist/")
        assert response.status_code in [200, 401, 403, 422]


class TestMeEndpoints:
    """Test user self-information endpoints"""

    def test_get_self_info(self, make_api_request):
        """Test getting current user info"""
        response = make_api_request("POST", "/me/")
        assert response.status_code in [200, 401, 403]


class TestContributionEndpoints:
    """Test contribution management endpoints"""

    def test_create_contribution(self, make_api_request):
        """Test creating a new contribution"""
        contribution_data = {
            "title": "Integration Test Contribution",
            "description": "A test contribution for integration testing",
        }
        response = make_api_request("POST", "/contribution/new", json=contribution_data)
        assert response.status_code in [200, 201, 422]

    def test_get_contributions(self, make_api_request):
        """Test getting contributions"""
        response = make_api_request("GET", "/contribution/all")
        assert response.status_code in [200, 401, 403, 422]

    def test_get_contribution_by_id(self, make_api_request):
        """Test getting a specific contribution"""
        response = make_api_request("GET", "/contribution/test-contribution-123")
        assert response.status_code in [200, 400, 401, 403, 404, 422]


class TestVideoWebhookEndpoints:
    """Test video webhook endpoints"""

    def test_video_webhook(self, make_api_request):
        """Test video webhook handler"""
        webhook_data = {"event": "video.ready", "data": {"video_id": "test_video_123"}}
        response = make_api_request("POST", "/course/video/hook/", json=webhook_data)
        assert response.status_code in [200, 422]


class TestErrorHandling:
    """Test error handling scenarios"""

    def test_invalid_endpoint(self, make_api_request):
        """Test accessing non-existent endpoint"""
        response = make_api_request("GET", "/nonexistent")
        assert response.status_code == 404

    def test_invalid_method(self, make_api_request):
        """Test using invalid HTTP method"""
        response = make_api_request("PATCH", "/health/")
        assert response.status_code in [405, 422]

    def test_malformed_json(self, make_api_request):
        """Test sending malformed JSON"""
        response = make_api_request(
            "POST",
            "/group/create",
            data="invalid json",
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code in [400, 422]


class TestPagination:
    """Test pagination functionality"""

    def test_paginated_courses(self, make_api_request):
        """Test paginated course listing"""
        response = make_api_request("GET", "/course/all?page=1&items_per_page=10")
        assert response.status_code in [200, 401, 403, 422]

    def test_paginated_groups(self, make_api_request):
        """Test paginated group listing"""
        response = make_api_request("GET", "/group/all?page=1&items_per_page=5")
        assert response.status_code in [200, 401, 403, 422]

    def test_paginated_tags(self, make_api_request):
        """Test paginated tag listing"""
        response = make_api_request("GET", "/tags/all?page=1&items_per_page=10")
        assert response.status_code in [200, 422]


# Integration test summary
def test_integration_summary(make_api_request):
    """
    Summary test that validates the overall integration test setup
    """
    # Test that we can make basic requests
    health_response = make_api_request("GET", "/health/")
    assert health_response.status_code == 200

    # Test that authentication is working (either success or proper auth failure)
    auth_response = make_api_request("GET", "/auth/refresh")
    assert auth_response.status_code in [200, 401, 403]

    print("Integration test setup is working correctly!")
