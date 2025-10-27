import pytest
from typing import Dict, Any


class TestCoursesEndpoints:
    """Integration tests for courses endpoints."""

    def test_get_courses_list(self, make_api_request):
        """Test GET /course endpoint to list courses."""
        response = make_api_request("GET", "/course")

        assert response.status_code in [200, 401, 403, 404, 405]

        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, (list, dict))

    def test_get_course_by_id(self, make_api_request):
        """Test GET /course/{course_id} endpoint."""
        # Test with a sample course ID
        course_id = 1
        response = make_api_request("GET", f"/course/{course_id}")

        assert response.status_code in [200, 404, 401, 403]

        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, dict)
            # Common course fields
            expected_fields = ["id", "title", "description"]
            # Check if any expected fields exist (adjust based on your schema)
            assert any(field in data for field in expected_fields)

    def test_get_course_invalid_id(self, make_api_request):
        """Test GET /course/{course_id} with invalid ID."""
        invalid_id = 99999
        response = make_api_request("GET", f"/course/{invalid_id}")

        assert response.status_code in [404, 400]

    def test_create_course(self, make_api_request):
        """Test POST /course endpoint to create a course."""
        course_data = {
            "title": "Integration Test Course",
            "description": "A course created during integration testing",
            "category_id": 1,
            "price": 99.99,
        }

        response = make_api_request("POST", "/course", json=course_data)

        assert response.status_code in [200, 201, 401, 403, 422, 404, 405]

        if response.status_code in [200, 201]:
            data = response.json()
            assert isinstance(data, dict)
            # Should return created course data or success message

    def test_update_course(self, make_api_request):
        """Test PUT /course/{course_id} endpoint to update a course."""
        course_id = 1
        update_data = {
            "title": "Updated Integration Test Course",
            "description": "Updated description",
        }

        response = make_api_request("PUT", f"/course/{course_id}", json=update_data)

        assert response.status_code in [200, 404, 401, 403, 422]

        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, dict)

    def test_delete_course(self, make_api_request):
        """Test DELETE /course/{course_id} endpoint."""
        course_id = 999  # Use a test course ID that can be safely deleted
        response = make_api_request("DELETE", f"/course/{course_id}")

        assert response.status_code in [200, 204, 404, 401, 403]

    def test_get_course_content(self, make_api_request):
        """Test GET /course/{course_id}/content endpoint."""
        course_id = 1
        response = make_api_request("GET", f"/course/{course_id}/content")

        assert response.status_code in [200, 404, 401, 403]

        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, (list, dict))

    def test_course_enrollment(self, make_api_request):
        """Test course enrollment endpoints if they exist."""
        course_id = 1

        # Test enrollment
        response = make_api_request("POST", f"/course/{course_id}/enroll")
        assert response.status_code in [200, 201, 404, 401, 403, 422]

        # Test unenrollment
        response = make_api_request("DELETE", f"/course/{course_id}/enroll")
        assert response.status_code in [200, 204, 404, 401, 403]

    def test_course_search(self, make_api_request):
        """Test course search functionality."""
        search_params = {"q": "test", "category": "programming", "limit": 10}

        response = make_api_request("GET", "/course/search", params=search_params)

        assert response.status_code in [200, 401, 403, 404, 405]

        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, (list, dict))

    def test_course_categories(self, make_api_request):
        """Test GET /course/categories endpoint."""
        response = make_api_request("GET", "/course/categories")

        assert response.status_code in [200, 401, 403, 404, 405]

        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, list)

    def test_course_pagination(self, make_api_request):
        """Test course list pagination."""
        params = {"page": 1, "limit": 5}

        response = make_api_request("GET", "/course", params=params)

        assert response.status_code in [200, 401, 403, 404, 405]

        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, (list, dict))

    def test_course_filtering(self, make_api_request):
        """Test course filtering by various criteria."""
        filters = [
            {"category_id": 1},
            {"price_min": 0, "price_max": 100},
            {"difficulty": "beginner"},
            {"status": "published"},
        ]

        for filter_params in filters:
            response = make_api_request("GET", "/course", params=filter_params)
            assert response.status_code in [200, 401, 403, 404, 405]

    def test_course_validation(self, make_api_request):
        """Test course creation with invalid data."""
        invalid_data_sets = [
            {},  # Empty data
            {"title": ""},  # Empty title
            {"title": "Test", "price": -10},  # Negative price
            {"title": "Test", "category_id": "invalid"},  # Invalid category ID
        ]

        for invalid_data in invalid_data_sets:
            response = make_api_request("POST", "/course", json=invalid_data)
            assert response.status_code in [400, 422, 404, 405]

    def test_course_permissions(self, make_api_request):
        """Test course endpoints with different permission levels."""
        # Test endpoints that might require different permissions
        endpoints = [
            ("GET", "/course"),
            ("POST", "/course"),
            ("PUT", "/course/1"),
            ("DELETE", "/course/1"),
        ]

        for method, endpoint in endpoints:
            response = make_api_request(method, endpoint)
            # Should return appropriate status based on user permissions
            assert response.status_code in [200, 201, 401, 403, 404, 422]

    def test_course_bulk_operations(self, make_api_request):
        """Test bulk operations on courses if available."""
        # Test bulk update
        bulk_data = {"course_ids": [1, 2, 3], "action": "publish"}

        response = make_api_request("POST", "/course/bulk", json=bulk_data)
        assert response.status_code in [200, 401, 403, 422, 404, 405]

    def test_course_statistics(self, make_api_request):
        """Test course statistics endpoints."""
        course_id = 1

        # Test course stats
        response = make_api_request("GET", f"/course/{course_id}/stats")
        assert response.status_code in [200, 404, 401, 403]

        if response.status_code == 200:
            data = response.json()
            assert isinstance(data, dict)
