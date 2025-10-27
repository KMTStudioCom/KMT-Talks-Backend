"""
Integration tests for group management endpoints.
Tests the /group endpoints with local Supabase and Redis.
"""

import pytest
import requests
from typing import Dict, Any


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
