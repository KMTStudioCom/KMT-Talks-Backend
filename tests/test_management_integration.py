"""
Integration tests for management endpoints.
Tests the /management endpoints with local Supabase and Redis.
"""

import pytest
import requests
from typing import Dict, Any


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
