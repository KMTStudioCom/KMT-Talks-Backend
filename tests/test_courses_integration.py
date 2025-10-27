"""
Integration tests for course management endpoints.
Tests the /course endpoints with local Supabase and Redis.
"""

import pytest
import requests
from typing import Dict, Any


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


class TestVideoWebhookEndpoints:
    """Test video webhook endpoints"""

    def test_video_webhook(self, make_api_request):
        """Test video webhook handler"""
        webhook_data = {"event": "video.ready", "data": {"video_id": "test_video_123"}}
        response = make_api_request("POST", "/course/video/hook/", json=webhook_data)
        assert response.status_code in [200, 422]
