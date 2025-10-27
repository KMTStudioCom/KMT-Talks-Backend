"""
Integration tests for health check endpoints.
Tests the /health endpoints with local Supabase and Redis.
"""

import pytest
import requests
from typing import Dict, Any


class TestHealthEndpoints:
    """Test health check endpoints"""

    def test_health_check(self, make_api_request):
        """Test basic health check"""
        response = make_api_request("GET", "/health/")
        assert response.status_code == 200


class TestRootEndpoint:
    """Test root endpoint"""

    def test_root(self, make_api_request):
        """Test root endpoint"""
        response = make_api_request("GET", "/")
        assert response.status_code == 200
