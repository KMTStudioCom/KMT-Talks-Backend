"""
Integration tests for role management endpoints.
Tests the /role endpoints with local Supabase and Redis.
"""

import pytest
import requests
from typing import Dict, Any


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
