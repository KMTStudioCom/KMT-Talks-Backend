#!/usr/bin/env python3
"""
Integration Test Runner for API Endpoints

This script runs integration tests against a live API instance.
It assumes that:
1. The API is running on localhost:8080
2. Local Supabase is running on localhost:54321
3. Local Redis is running on localhost:6379
4. .env.test file is configured with TESTING_API_TOKEN

Usage:
    python tests/run_tests.py                    # Run all tests
    python tests/run_tests.py --auth             # Run only auth tests
    python tests/run_tests.py --health           # Run only health tests
    python tests/run_tests.py --fast             # Run only fast tests
    python tests/run_tests.py --verbose          # Run with verbose output
    python tests/run_tests.py --help             # Show help
"""

import argparse
import subprocess
import sys
import os
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(
        description="Run integration tests for API endpoints"
    )

    # Test selection arguments
    parser.add_argument(
        "--auth", action="store_true", help="Run authentication tests only"
    )
    parser.add_argument(
        "--health", action="store_true", help="Run health check tests only"
    )
    parser.add_argument("--courses", action="store_true", help="Run courses tests only")
    parser.add_argument(
        "--activity", action="store_true", help="Run activity tests only"
    )
    parser.add_argument("--groups", action="store_true", help="Run groups tests only")
    parser.add_argument(
        "--management", action="store_true", help="Run management tests only"
    )
    parser.add_argument(
        "--other", action="store_true", help="Run other endpoints tests only"
    )

    # Test filtering arguments
    parser.add_argument("--fast", action="store_true", help="Run only fast tests")
    parser.add_argument("--slow", action="store_true", help="Run only slow tests")
    parser.add_argument(
        "--integration", action="store_true", help="Run only integration tests"
    )

    # Output arguments
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    parser.add_argument("--quiet", "-q", action="store_true", help="Quiet output")
    parser.add_argument("--no-header", action="store_true", help="Skip header output")

    # Test execution arguments
    parser.add_argument(
        "--parallel", "-n", type=int, help="Run tests in parallel (number of workers)"
    )
    parser.add_argument(
        "--failfast", "-x", action="store_true", help="Stop on first failure"
    )
    parser.add_argument(
        "--capture", choices=["yes", "no", "sys"], default="yes", help="Capture output"
    )

    # Environment arguments
    parser.add_argument(
        "--env-file", default=".env.test", help="Environment file to use"
    )
    parser.add_argument(
        "--api-url", default="http://localhost:8080", help="API base URL"
    )

    args = parser.parse_args()

    # Print header unless suppressed
    if not args.no_header:
        print("=" * 60)
        print("API Integration Test Runner")
        print("=" * 60)
        print(f"API URL: {args.api_url}")
        print(f"Environment file: {args.env_file}")
        print()

    # Check if environment file exists
    if not os.path.exists(args.env_file):
        print(f"Error: Environment file '{args.env_file}' not found!")
        print(
            "Please create the environment file with TESTING_API_TOKEN and other required variables."
        )
        sys.exit(1)

    # Build pytest command
    cmd = ["python", "-m", "pytest"]

    # Add test selection
    test_files = []
    if args.auth:
        test_files.append("tests/test_auth.py")
    if args.health:
        test_files.append("tests/test_health.py")
    if args.courses:
        test_files.append("tests/test_courses.py")
    if args.activity:
        test_files.append("tests/test_activity.py")
    if args.groups:
        test_files.append("tests/test_groups.py")
    if args.management:
        test_files.append("tests/test_management.py")
    if args.other:
        test_files.append("tests/test_other_endpoints.py")

    # If no specific tests selected, run all
    if not test_files:
        test_files = ["tests/"]

    cmd.extend(test_files)

    # Add markers
    markers = []
    if args.fast:
        markers.append("fast")
    if args.slow:
        markers.append("slow")
    if args.integration:
        markers.append("integration")

    if markers:
        cmd.extend(["-m", " and ".join(markers)])

    # Add output options
    if args.verbose:
        cmd.append("-v")
    if args.quiet:
        cmd.append("-q")

    # Add execution options
    if args.parallel:
        cmd.extend(["-n", str(args.parallel)])
    if args.failfast:
        cmd.append("-x")

    # Add capture option
    if args.capture == "no":
        cmd.append("-s")
    elif args.capture == "sys":
        cmd.append("--capture=sys")
    else:
        cmd.append("--capture=fd")  # Default capture mode

    # Set environment variables
    env = os.environ.copy()
    env["PYTEST_CURRENT_TEST"] = "true"

    # Run the tests
    try:
        print(f"Running command: {' '.join(cmd)}")
        print()
        result = subprocess.run(cmd, env=env)
        sys.exit(result.returncode)
    except KeyboardInterrupt:
        print("\nTest execution interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"Error running tests: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
