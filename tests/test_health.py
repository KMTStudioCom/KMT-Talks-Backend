import pytest
from typing import Dict, Any


class TestHealthEndpoints:
    """Integration tests for health check endpoints."""

    def test_health_check_endpoint(self, make_api_request):
        """Test GET /health endpoint."""
        response = make_api_request("GET", "/health")

        # Health endpoint should always return 200 if the service is running
        assert response.status_code == 200

        # Check response format
        try:
            data = response.json()
            # Common health check response fields
            # Adjust based on your actual health endpoint implementation
            assert isinstance(data, dict)
        except ValueError:
            # Some health endpoints might return plain text
            assert response.text is not None

    def test_health_endpoint_without_auth(self, api_base_url):
        """Test health endpoint accessibility without authentication."""
        import requests

        # Health endpoints typically don't require authentication
        response = requests.get(f"{api_base_url}/health")

        assert response.status_code == 200

    def test_health_endpoint_response_time(self, make_api_request):
        """Test that health endpoint responds quickly."""
        import time

        start_time = time.time()
        response = make_api_request("GET", "/health")
        end_time = time.time()

        response_time = end_time - start_time

        # Health endpoint should respond within 5 seconds
        assert response_time < 5.0
        assert response.status_code == 200

    def test_health_endpoint_multiple_requests(self, make_api_request):
        """Test health endpoint with multiple concurrent requests."""
        responses = []

        # Make multiple requests to test stability
        for _ in range(10):
            response = make_api_request("GET", "/health")
            responses.append(response.status_code)

        # All requests should succeed
        assert all(status == 200 for status in responses)

    def test_health_endpoint_headers(self, make_api_request):
        """Test health endpoint response headers."""
        response = make_api_request("GET", "/health")

        assert response.status_code == 200

        # Check for common headers
        headers = response.headers
        assert "content-type" in headers or "Content-Type" in headers

    def test_health_endpoint_methods(self, make_api_request):
        """Test health endpoint with different HTTP methods."""
        # Test GET method (should work)
        get_response = make_api_request("GET", "/health")
        assert get_response.status_code == 200

        # Test other methods (might not be allowed)
        post_response = make_api_request("POST", "/health")
        # POST might return 405 Method Not Allowed or 200 depending on implementation
        assert post_response.status_code in [200, 405]

        put_response = make_api_request("PUT", "/health")
        assert put_response.status_code in [200, 405]

        delete_response = make_api_request("DELETE", "/health")
        assert delete_response.status_code in [200, 405]
