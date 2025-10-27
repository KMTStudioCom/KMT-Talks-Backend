## [0.2.39] - 2025-08-25

### Added

- Added comprehensive OG (Open Graph) banner integration system:
  - Added `app/utils/og_token.py` module for generating OG URLs with course data.
  - Enhanced contribution preview system to use frontend OG banner generation with fallback to local generation.
  - Added OG URL generation and image downloading functionality for course banners.
  - Added support for downloading OG banners from frontend and uploading to R2 storage.

- Added extensive test suite infrastructure:
  - Added `tests/run_integration_tests.py` and `tests/run_tests.py` for comprehensive test execution.
  - Added integration test modules for all major endpoints:
    - `test_activity_integration.py` - Activity tracking endpoints
    - `test_auth_integration.py` - Authentication endpoints  
    - `test_courses_integration.py` - Course management endpoints
    - `test_groups_integration.py` - Group management endpoints
    - `test_health_integration.py` - Health check endpoints
    - `test_management_integration.py` - Management endpoints
    - `test_roles_integration.py` - Role management endpoints
    - `test_remaining_endpoints_integration.py` - Additional endpoint coverage
  - Added `test_all_endpoints_integration.py` for comprehensive endpoint testing.
  - Added `test_endpoints.py`, `test_other_endpoints.py`, `test_health.py`, and `test_management.py` for unit testing.
  - Enhanced existing test modules with improved coverage and error handling.

- Added enhanced database and error handling:
  - Added `InvalidUUIDError` exception class for better UUID validation error handling.
  - Enhanced retry mechanism with configurable parameters and better error logging.
  - Added database wrapper improvements for better connection handling.

### Changed

- Enhanced contribution banner generation workflow:
  - Modified contribution preview to prioritize frontend OG banner generation over local generation.
  - Updated banner generation logging to distinguish between OG and fallback generation methods.
  - Enhanced error handling for OG banner download failures with automatic fallback.

- Improved course creation and management:
  - Enhanced course creation endpoint to properly handle view_scope enum values.
  - Improved course completion status checking with better null handling.
  - Updated course router with better error handling and data validation.

- Enhanced test infrastructure:
  - Updated `pytest.ini` configuration for better test execution.
  - Improved test fixtures and API request handling across all test modules.
  - Enhanced test coverage for edge cases and error scenarios.

- Improved configuration and utility modules:
  - Enhanced config module with better environment variable handling.
  - Updated database wrapper with improved retry logic and connection management.
  - Enhanced error handling across multiple service modules.

### Fixed

- Fixed course creation view_scope enum handling to properly convert enum values to strings.
- Fixed course completion status validation to handle empty result sets properly.
- Fixed UUID validation error handling across multiple endpoints.
- Fixed database retry mechanism configuration and error propagation.
- Fixed test module imports and dependencies for better test isolation.

## [0.2.38] - 2025-08-24

### Added

- Added comprehensive contribution workflow improvements:
  - Added `send_approve_notification_email()` function for notifying admins when contributions are approved.
  - Added new email template `approve_notification.html` for contract processing notifications.
  - Added `force_update_thumbnail` parameter to submission preview endpoint for forcing thumbnail refresh.
  - Added `APPROVED_CONTRIBUTION_NOTIFICATION_EMAIL` configuration setting for admin notifications.
  - Added `BACKEND_URL` optional configuration setting.
  - Added `InvalidSubmissionStatusError` exception for better error handling.

- Enhanced contract management system:
  - Added contract type parameter (`unsigned`/`signed`) to contract upload endpoint.
  - Added support for both unsigned and signed contract uploads with proper naming.
  - Added admin permission verification for contract upload operations.
  - Added separate database fields for unsigned and signed contract links.

- Improved contribution status management:
  - Added support for `processing` status in file upload validation.
  - Added automatic status update to `processing` during file upload.
  - Added status validation for contribution release operations.
  - Added automatic status update to `released` when contributions are released.

### Changed

- Enhanced email system functionality:
  - Simplified `send_email()` function by removing `to_name` parameter for cleaner interface.
  - Updated all email sending functions to use simplified email interface.
  - Improved email template processing and error handling.

- Improved contribution approval workflow:
  - Modified approval process to send both user notification and admin notification emails.
  - Enhanced error logging for email sending operations.

- Enhanced coupon generation:
  - Simplified coupon code format from `CC{course_id}-{uuid}` to `CC{uuid}` for better uniqueness.

- Improved file submission preview:
  - Enhanced preview endpoint to return local thumbnail URLs pointing to contribution thumbnail endpoint.
  - Added force thumbnail update capability for better content management.

### Fixed

- Fixed contribution release validation to properly check contribution status.
- Fixed contract upload endpoint to require proper admin permissions.
- Fixed email template references and removed unused attachment handling.

### Removed

- Removed unused contract download endpoint that was not implemented.
- Removed unused PDF attachment handling code from email utilities.

## [0.2.37] - 2025-08-22

### Added

- Added comprehensive thumbnail system for contributions with Google Drive integration:
  - Added `GET /contribution/{contribution_uid}/{filename}/thumbnail` endpoint for retrieving thumbnails from Google Drive with Redis caching.
  - Added `POST /contribution/{contribution_uid}/content/thumbnail/invalidate` endpoint for manual cache invalidation.
  - Added optional `refresh` query parameter to thumbnail endpoint for forcing fresh retrieval from Google Drive.
  - Implemented Redis caching with 1-hour TTL (3600 seconds) for improved performance.
  - Added automatic thumbnail detection for custom thumbnails (files ending with "_thumbnail").
  - Added fallback to Google Drive's auto-generated thumbnail API when custom thumbnails are not available.
  - Added R2 storage integration for permanent thumbnail storage during video download process.
  - Added comprehensive error handling and logging for thumbnail operations.
  - Added authentication and ownership verification for cache invalidation operations.

- Added thumbnail service functions:
  - `get_contribution_file_thumbnail()` - Main function with Redis caching support.
  - `get_contribution_file_thumbnail_with_freshness_check()` - Enhanced retrieval with force refresh capability.
  - `invalidate_thumbnail_cache()` - Cache invalidation for specific files or all thumbnails.
  - `_get_thumbnail_from_gdrive()` - Retrieves thumbnails from Google Drive folder.
  - `_download_gdrive_thumbnail()` - Downloads using Google Drive thumbnail API.
  - `_upload_thumbnail_to_r2()` - Uploads thumbnails to R2 for permanent storage.

### Technical Details

- Cache key format: `thumbnail:{contribution_uid}:{filename}` for organized cache management.
- Supports both custom thumbnails and auto-generated thumbnails from Google Drive.
- Implements proper StreamingResponse for efficient image delivery.
- Uses existing Google Drive OAuth authentication and R2 upload patterns.
- Includes bulk cache invalidation using Redis pattern matching.

## [0.2.36] - 2025-08-22

### Changed

- Updated contribution system to use default contribution group instead of creating new groups:
  - Modified `POST /contribution/{contribution_uid}/submit` to use `DEFAULT_CONTRIBUTION_GROUP_ID` from config.
  - Refactored `create_group_and_course` to `create_course_for_contribution` function.
  - Updated response to include `group_id` instead of `group_data`.

- Enhanced course visibility controls:
  - Added `enable` parameter to `GET /group/{group_id}/course` endpoint for filtering enabled/disabled courses.
  - Updated course search endpoints to only show enabled and public courses by default.
  - Modified `GET /course/all` to properly handle `enable=false` parameter with admin permission checks.
  - Updated course count functions to only count enabled courses by default.

- Improved contribution management:
  - Enhanced `GET /contribution/all` to support comma-separated status filtering (e.g., "pending,approved").
  - Updated error handling to use standardized error classes (`InvalidPayloadError`).

- Email system improvements:
  - Added `bcc_to_admin` parameter to `send_email` function for additional admin notifications.
  - Removed automatic Slack BCC from released email notifications.

### Fixed

- Fixed database field reference from `courses.enabled` to `courses.enable` in category courses endpoint.
- Corrected course filtering logic to properly show only enabled courses by default.

### Removed

- Commented out (disabled) `POST /{contribution_uid}/channel/banner` endpoint for group banner updates.

### Added

- Added `DEFAULT_CONTRIBUTION_GROUP_ID` configuration setting.
- Added database retry configuration options to environment variables.
- Added additional email and Slack configuration options to environment template.

## [0.2.35] - 2025-06-26

### Added

- Add `contribution` related endpoints for course contribution:
    - `POST /contribution/new` for creating a new contribution from a form submission.
    - `GET /contribution/{contribution_uid}/preview` for generating a submission preview from files.
    - `POST /contribution/{contribution_uid}/submit` for submitting a contribution for review.
    - `POST /contribution/{contribution_uid}/approve` for approving a course contribution.
    - `POST /contribution/{contribution_uid}/reject` for rejecting a course contribution.
    - `POST /contribution/{contribution_uid}/bond` for bonding the authenticated user's account to a contribution.
    - `GET /contribution/{contribution_uid}/bond` for retrieving the account information for the user bonded to a contribution.
    - `POST /contribution/{contribution_uid}/upload_file` for uploading a file to a contribution.
    - `GET /contribution/{contribution_uid}/upload_status` for getting the file upload status of a contribution.
- Add email notification for submission finished.
- Add utils for Google Drive, Google API, Resend (Email) and Slack.
- Add `course_contribution` table for storing contribution data.

## [0.2.34] - 2025-06-15

### Changed

- `update_coupon` now accepts `max_usage` as -1 for unlimited usage.
- Transaction records for course creation and daily check-ins now include `tx_type` for better categorisation.
- Improved documentation for `/course/{course_id}/unlock` and `/course/{course_id}/view_mins` endpoints.

## [0.2.33] - 2025-05-19

### Added

- add GET `/course/{course_id}/view_mins` endpoint for getting course view mins.
- add POST `/update_yesterday_content_view_count` endpoint for updating yesterday content view count.
- add POST `/get_all_content_view_count_by_date_period` endpoint for getting all content view count by date period.

## [0.2.32] - 2025-05-08

### Added

- add GET `/me` endpoint for querying user own info.

### Changed

- update `/waitlist` to use key from studio. 
- admin now have permission to view any courses. 
- `/coupon/update/{code}` is now accepting data 0 and change it to null.

## [0.2.31] - 2025-04-26

### Added

- add POST `/waitlist` endpoint for adding user to the waitlist.

- add GET `/waitlist` endpoint for getting waitlist.


## [0.2.3] - 2025-04-25

### Added

- add GET `/portfolio/{payload}` endpoint for getting portfolio info.

- add POST `/portfolio/update` endpoint for updating portfolio info.

## [0.2.2] - 2025-04-21

### Added

- add GET `/daily_checkin/info` endpoint for getting daily checkin info.

- add GET `/daily_checkin/info/{uid}` endpoint for getting daily checkin info by uid.

### Fixed

- fix daily checkin info not return correct data.

- fix docs and schema examples.


## [0.2.1] - 2025-04-10

### Added

- Added GET `/courses/unlocked/{payload}` endpoint for querying user unlocked courses

### Fixed

- Fixed owner not got unlock to view uploaded courses.



## [0.2.1] - 2025-04-10

### Added

- Added POST `/{course_id}/unlock` endpoint for unlocking course

- Added virtual currency system:
  - Added `/coin/balance/{payload}` endpoint for querying user balance
  - Added `/tx` related endpoints for handling transaction records:
    - Added `/tx/list/{payload}` endpoint for listing user transactions with pagination
    - Added `/tx/id/{txid}` endpoint for retrieving specific transaction details
    - Added transaction utility classes encapsulating transaction logic
    - Added transaction schemas for data validation and documentation
    - Added transaction services for database operations and business logic

- Added daily check-in system:
  - Added POST `/daily_checkin` endpoint providing daily check-in functionality
  - Users receive 100 coins as reward upon completing check-in
  - Protection against duplicate check-ins

- Added coupon system:
  - Added GET `/coupon/{code}` endpoint for retrieving coupon information
  - Added POST `/coupon/` endpoint for creating new coupons
  - Added POST `/coupon/update/{code}` endpoint for updating coupons
  - Added POST `/coupon/disable/{code}` endpoint for disabling coupons
  - Coupon management requires special permissions

- Added balance system:
  - Added utils/balance utility classes for handling user balance changes
  - Support for checking balance and updating balance

- Refactored Supabase database:
  - Added migration scripts for managing database structure
  - Improved database testing and connection checks
  
## [0.2.0] - 2025-02-24

### Fixed

- fix missing `RedisError` on general error handler.

## [0.1.102] - 2025-02-05

### Fixed

- fix `/category/all` pagination not working porperly.

- fix 500 error of GET `/tutors/all`.

### Changed

- GET `/course/all` now have a category_id filter.

### Added

- add GET `/category/search/{search_payload}` for search categories.

## [0.1.101] - 2025-01-29

Happy New Year! 🎉

### Changed

- Change POST `/auth/todo/logout` to POST `/auth/logout`.

- all token required endpoint now will check the token have been logged out or not.

- GET `/management/landing_page` now will return more course data.

### Added

- add redis and redis_connection_test.

- Add Redis related ENV. 

## [0.1.100] - 2025-01-21

### Changed

- move all exception to utils.errors

- add pagination to GET `/course/{course_id}/content`

- `/course/video/hook` will now auto generate thumbnail if not provided.

### Fixed

- fix GET `/course/{course_id}/content` raise Database error when no content found.

- fix GET `/group/id/{group_id}` raise Database error when no group found.

### Added 

- add POST `/course/{course_id}/{content_id}/thumbnail/update` for update content's thumbnail.




## [0.1.99] - 2025-01-03

### Changed

- POST `/tags/{tag_id}/delete` now become DELETE `/tags/{tag_id}`.

- POST `/tutors/{tutor_id}/delete` now become DELETE `/tutors/{tutor_id}`.

- GET `/course/{course_id}` now become GET `/course/{course_id}/info`.

### Added

- add `category` related endpoint. 

    - GET `/category/all` for getting all categories.

    - GET `/category/{search_payload}/courses` for getting courses under {search_payload}.

    - GET `/category/{category_payload}` for getting specific category.

    - POST `/category/create` for creating new category.

    - POST `/category/{category_id}/update` for updating category.

    - DELETE `/category/{category_id}` for deleting category.

- add `category` to:

    - GET `/course/{course_id}/info`'s body.

    - POST `/course/create`'s request and response body.

    - POST `/course/{course_id}/update`'s request and response body.

    - GET `/course/search/{search_payload}`'s response body.

## [0.1.98] - 2024-12-30

### Fixed

- POST `/course/create` now can handle `tutors` and `tags` as list of ids correctly.

- POST `/group/create` now can handle `tags` as list of ids correctly.

- GET `/group/me` now can handle `tags` info correctly.

- POST `/update/{group_id}` now can handle `tags` as list of ids correctly.

### Changed

- GET `/group/me` now accept `group_global` query to get global group info.

- POST `/role/grant` now accept data as json instead of query.

- POST `/role/revoke` now accept data as json instead of query.

- GET `/group/all` will now return tags data.


## [0.1.97] - 2024-12-29

### Added

- add POST `/course/{course_id}/content/{content_id}/replace` for replacing video.

- add POST `/group/{group_id}/image/{image_id}/remove` for removing group image.

- add POST `/group/all` for getting all groups.

- add POST `/group/{group_id}/member/add` for adding member to group with view role.

- add POST `/role/revoke` for revoking role of user.

## [0.1.96] - 2024-12-29

### Changed

- GET `/group/{group_id}/members` now will return `count` and `data` in response.

- GET `/roles/all` now will return more data in response.

- rename `/role/totest/grant` to `/role/grant`.

### Added

- added optional role filter on GET `/group/{group_id}/members`.

- added `/role/{role_payload}/info` for getting role info.

## [0.1.95] - 2024-12-20

### Changed

- tutors and tags in `/course/{course_id}/update` are now accept list of ids.

- GET `/group/{group_id}/image` is now working.

- GET `/group/{group_id}/members` is now working.

- for any `search` endpoint, now will return `count` and `data` in response.

- for any `/all` endpoint except `/roles/all`, now will return `count` and `data` in response.


### Added   

- GET `/tags/all` for getting all tags.

- GET `/tags/search/{search_payload}` for search tags.

- GET`/tags/{tag_id}` for getting specific tag.

- POST `/tags/create` for creating new tag.

- POST `/tags/{tag_id}/update` for updating tag.

- POST `/tags/{tag_id}/delete` for deleting tag.

- GET `/tutors/all` for getting all tutors.

- GET `/tutors/search/{search_payload}` for search tutors.

- GET `/tutors/{tutor_id}` for getting specific tutor.

- POST `/tutors/create` for creating new tutor.

- POST `/tutors/{tutor_id}/update` for updating tutor.

- POST `/tutors/{tutor_id}/delete` for deleting tutor.

- POST `/tutors/{tutor_id}/avatar` for updating tutor avatar.

### Removed

- any endpoints under `/management/tags` and `/management/tutors` are removed.

## [0.1.94] - 2024-12-11

### Changed

- GET `/management/tutors/search/{search_payload}` no need jwt to access anymore.

- GET `/management/tutors/all` no need jwt to access anymore.

- GET `/management/tags/search/{search_payload}` no need jwt to access anymore.

- GET `/management/tags/all` no need jwt to access anymore.

## [0.1.93] - 2024-12-10

### Changed

- GET `/management/tutors/search/{search_payload}` no need permission to access anymore.

- GET `/management/tutors/all` no need permission to access anymore.

- GET `/management/tags/search/{search_payload}` no need permission to access anymore.

- GET `/management/tags/all` no need permission to access anymore.

## [0.1.92] - 2024-12-09

### Fixed

- Fixed GET `/management/user/all` pagination not working porperly.

- Fixed GET `/courses/all` pagination not working porperly.

- Fixed GET `/management/landing_page/history` pagination not working porperly.

- Fixed GET `/management/tags/all` pagination not working porperly.


## [0.1.91] - 2024-12-09

### Added

- GET `/management/tutors/search/{search_payload}` for search tutors.

- GET `/management/tags/search/{search_payload}` for search tags.

- GET `/management/tags/all` for getting all tags.

- GET `/management/tutors/all` for getting all tutors.

## [0.1.9] - 2024-12-08

### Changed 

- POST `/course/{course_id}/update` can now update Tags and Tutors.

- GET `/course/{course_id}` now will return Tags and Tutors.

### Added

- add GET `/management/user/all` for getting all user.

- add GET `/management/user/{user_id}/activity/history` for getting specific user's activity history.

- add GET `/management/user/search/{search_payload}` for search users.



## [0.1.83] - 2024-11-28

### Fixed

- Fixed sorting error of GET `/management/landing_page/history`.

- Fixed `course/{course_id}/content/{content_id}` return wrong thumbnail_uri problem. 

- Fixed `/activity/content_view` cant accept `0` problem.

- update docs.

### Changed

- `/activity/content_view` now will return more data in response.

- add `latest` and `enable` query support on `/management/landing_page/version/{version_id}` endpoint.


## [0.1.82] - 2024-11-25

### Fixed

- Fixed Database error of GET `/management/landing_page`.


## [0.1.81] - 2024-11-24

### Fixed

- Fixed 422 error of POST `/activity/content_view`.

## [0.1.8] - 2024-11-23

### Changed

- endpoint GET `/activity/history` now will return last viewed started course base on content view time, and should be sort by content view time.


## [0.1.72] - 2024-11-21

### Changed

- endpoint GET `/management/landing_page` now will return related course data base on `type`, `courses` and `max_courses` in landing page json.

## [0.1.72] - 2024-11-21

### Fixed

- fix endpoint `/course/{course_id}/content/{content_id}/update` thumbnail update error.

- fix wrong data type `tutor` in schema `Course_status_data `.

## [0.1.71] - 2024-11-14

### Fixed

- fix endpoint `/course/{course_id}/update` Database error.

### Changed

- `/auth/todo/logout` will now return true, but nothing will happen yet.


## [0.1.7] - 2024-11-13

### Added

- add endpoint GET `/management/landing_page` for getting enabled landing page json.

- add endpoint POST `/management/landing_page` for updating landing page json.

- add endpoint GET `/management/landing_page/history` for querying landing page history version.

- add endpoint GET `/management/landing_page/{version_id}` for getting specific landing page version.

- add endpoint POST `/management/landing_page/{version_id}/enable` to enable specific landing page version.

- add endpoint GET `/activity/course/{course_id}` for getting course activity by course_id.

- add endpoint GET `/activity/history` for getting all activity history with pagination.


### Changed

- endpoint `/auth/refresh` is now available.

- replace all `Token_Data` with `User_Data`.

## [0.1.61] - 2024-11-06

### Fixed

- `/activity/content_view` accept json now.

- `/course/{course_id}/content` now return everything except `created_at`. 

- `/course/{course_id}/content/{content_id}` also return `summary` and `thumbnail_uri` now.

- `/course/{course_id}`return everything in the table now.

- `course/{course_id}/content/{content_id}` also return `thumbnail_uri` now.

## [0.1.6] - 2024-11-04

### Changed

- separate `content.py` from `course/router.py` for better readability.

- rename `created_at` to `first_view_at` at user_course_view_logs.

### Added

- add `summary`, `last_updated_at`, `ready_to_stream_at`, `thumbnail_uri` to contents table.

- add `last_updated_at` to courses table.

- add POST `/course/{course_id}/{content_id}/video/caption/{language_code}` for upload vtt caption for video.

- add GET `/course/{course_id}/{content_id}/video/captions` to get all available caption for the video.

- add `courses_count` in `/group/id/{group_id}`.

- add POST `/course/{course_id}/content/{content_id}/update` to update content info.

- add POST `/course/{course_id}/update` to update course info. 

- add POST `/course/search/{search_payload}` for simple search ( course title only ) function.



## [0.1.53] - 2024-10-21

### Changed

- change GET `/course/todo/{course_id}/info` to `/course/{course_id}`.

- change POST `/course/{course_id}/content/order`, now it can accept array of content_id, such as `[1,2,3]`


### Fixed

- fix `/course/{course_id}/content/order`, now it wont return `Update Content Data Validation Error`.

- `/group/id/{group_id}` will now return a object instead of array.

## [0.1.52] - 2024-10-21

### Added

- add tags to each endpoints for better documentation.

### Fixed

- fix `/course/{course_id}/content/{content_id}`, now it can return correct content.

## [0.1.51] - 2024-10-21

### Added

- add GET `/course/{course_id}/{content_id}/video/status` endpoint for checking video processing status.

### Fixed

- response of `/{course_id}/{content_id}/video/get_signed_upload_link` now return correct `upload_link`.

## [0.1.5] - 2024-10-21

### Added

- add POST `/{course_id}/{content_id}/video/get_signed_upload_link` endpoint for replacing the old `/{course_id}/{content_id}/video/get_upload_link`.

    - now `/{course_id}/{content_id}/video/get_signed_upload_link` support to get a upload link for a same video multiple times.

- add POST `/{course_id}/{content_id}/video/upload` endpoint for replacing the old `/{course_id}/{content_id}/video/upload`.

### Changed

- all new video will use `{%Y%m%d"}-{group_id}-{course_id}-{content_id}` as display name on cloudflare stream.

- hook will now also add max_duration_seconds to database. 

## [0.1.42] - 2024-10-17

### Fixed

- fix `/course/{course_id}/content` to support JSON.


## [0.1.41] - 2024-10-03

### Added

- add GET `/course/todo/{course_id}/info` endpoint for getting info to a course by course_id.



## [0.1.4] - 2024-10-03

### Added

- add POST `/{course_id}/content/order` endpoint for updating the order of content with {course_id}.

- add POST `/{course_id}/content` endpoint for creating a new content.

- add codepen origins.

### Changed

- POSTing to `/{course_id}/{content_id}/video/get_upload_link` no longer create a new content_id on content table.

- to create new content_id, POST `/{course_id}/content` first.

- one-time use video upload link now require to use tus, no longer support POST directly.

### Removed

- `GLOBAL` group will no longer return from any group related endpoint.




## [0.1.3] - 2024-09-19

### Added

- add user activity collect at endpoint:

    - `/course/{course_id}/content`

    - `/course/{course_id}/content/{course_id}`

- add user view activity collect endpoint `/activity/content_view`

- add course and content finish endpoint:

    - `/course/{course_id}/content/{content_id}/finish`

    - `/course/{course_id}/finish`

- add GET endpoint `/group/{group_id}/course`

    get all course belong to {group_id}

- add supabase connection test while starting

### Changed

- add optional jwt at `/course/{course_id}/content`


## [0.1.2] - 2024-09-14

### Added

- add endpoint GET `/{course_id}/content`

- add endpoint GET `/{course_id}/content/{content_id}`

- resize image if image is too big. #01

### Changed

- add more group info on `/group/me` #4

## [0.1.1] - 2024-09-09
 
### Added
 
- add endpoint POST `/group/{group_id}/image`.

- add endpoint POST `/role/totest/grant`.

### Changed
  
- include `global_roles` into JWT.
 
### Fixed
 
- fix origins.
