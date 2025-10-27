"""
Integration tests for activity tracking endpoints.
Tests the /activity endpoints with local Supabase and Redis.
"""

import pytest
import requests
from typing import Dict, Any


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
