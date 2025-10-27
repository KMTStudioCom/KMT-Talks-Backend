#!/usr/bin/env python3
"""
Enhanced test runner for separated integration tests.
Runs all integration test files and provides comprehensive reporting.
"""

import subprocess
import sys
import os
import time
import requests
from pathlib import Path

# Test configuration
API_BASE_URL = "http://localhost:8080"
HEALTH_CHECK_TIMEOUT = 30
HEALTH_CHECK_INTERVAL = 2

# List of integration test files to run
INTEGRATION_TEST_FILES = [
    "tests/test_health_integration.py",
    "tests/test_auth_integration.py",
    "tests/test_groups_integration.py",
    "tests/test_roles_integration.py",
    "tests/test_courses_integration.py",
    "tests/test_activity_integration.py",
    "tests/test_management_integration.py",
    "tests/test_remaining_endpoints_integration.py",
]


def check_health():
    """Check if the API server is healthy and ready for testing."""
    print(f"🔍 Checking API health at {API_BASE_URL}/health/...")

    start_time = time.time()
    while time.time() - start_time < HEALTH_CHECK_TIMEOUT:
        try:
            response = requests.get(f"{API_BASE_URL}/health/", timeout=5)
            if response.status_code == 200:
                print("✅ API server is healthy and ready for testing!")
                return True
        except requests.exceptions.RequestException as e:
            print(f"⏳ Waiting for API server... ({e})")
            time.sleep(HEALTH_CHECK_INTERVAL)

    print(f"❌ API server health check failed after {HEALTH_CHECK_TIMEOUT} seconds")
    print(f"   Make sure the server is running at {API_BASE_URL}")
    return False


def run_test_file(test_file):
    """Run a specific test file and return the result."""
    print(f"\n🧪 Running {test_file}...")
    print("=" * 60)

    try:
        # Run pytest with verbose output and capture results
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                test_file,
                "-v",
                "--tb=short",
                "--no-header",
                "--disable-warnings",
            ],
            capture_output=True,
            text=True,
            timeout=300,
        )

        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)

        return {
            "file": test_file,
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }

    except subprocess.TimeoutExpired:
        print(f"⏰ Test file {test_file} timed out after 5 minutes")
        return {
            "file": test_file,
            "returncode": -1,
            "stdout": "",
            "stderr": "Test timed out",
        }
    except Exception as e:
        print(f"❌ Error running {test_file}: {e}")
        return {"file": test_file, "returncode": -1, "stdout": "", "stderr": str(e)}


def print_summary(results):
    """Print a comprehensive summary of all test results."""
    print("\n" + "=" * 80)
    print("🏁 INTEGRATION TEST SUMMARY")
    print("=" * 80)

    total_files = len(results)
    passed_files = sum(1 for r in results if r["returncode"] == 0)
    failed_files = total_files - passed_files

    print(f"📊 Total test files: {total_files}")
    print(f"✅ Passed: {passed_files}")
    print(f"❌ Failed: {failed_files}")
    print(f"📈 Success rate: {(passed_files/total_files)*100:.1f}%")

    if failed_files > 0:
        print(f"\n❌ Failed test files:")
        for result in results:
            if result["returncode"] != 0:
                print(f"   • {result['file']} (exit code: {result['returncode']})")

    print("\n📋 Detailed Results:")
    for result in results:
        status = "✅ PASSED" if result["returncode"] == 0 else "❌ FAILED"
        print(f"   {status} - {result['file']}")

    print("\n" + "=" * 80)


def main():
    """Main test runner function."""
    print("🚀 Starting Integration Test Suite")
    print("=" * 80)
    print(f"API Base URL: {API_BASE_URL}")
    print(f"Test files to run: {len(INTEGRATION_TEST_FILES)}")

    # Check if API server is healthy
    if not check_health():
        print("\n❌ Cannot proceed with tests - API server is not healthy")
        print("💡 Make sure to start the API server with: python -m app.main")
        sys.exit(1)

    # Verify test files exist
    missing_files = []
    for test_file in INTEGRATION_TEST_FILES:
        if not Path(test_file).exists():
            missing_files.append(test_file)

    if missing_files:
        print(f"\n❌ Missing test files:")
        for file in missing_files:
            print(f"   • {file}")
        sys.exit(1)

    # Run all test files
    results = []
    start_time = time.time()

    for test_file in INTEGRATION_TEST_FILES:
        result = run_test_file(test_file)
        results.append(result)

    end_time = time.time()
    total_duration = end_time - start_time

    # Print comprehensive summary
    print_summary(results)
    print(f"⏱️  Total execution time: {total_duration:.2f} seconds")

    # Exit with appropriate code
    failed_count = sum(1 for r in results if r["returncode"] != 0)
    if failed_count > 0:
        print(f"\n❌ {failed_count} test file(s) failed")
        sys.exit(1)
    else:
        print(f"\n🎉 All {len(results)} test files passed successfully!")
        sys.exit(0)


if __name__ == "__main__":
    main()
