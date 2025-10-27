"""
Integration tests for authentication endpoints.
Tests the /auth endpoints with local Supabase and Redis.
"""

import pytest
import requests
from typing import Dict, Any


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
