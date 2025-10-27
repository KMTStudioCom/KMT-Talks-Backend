# Endpoints

so many endpoints. try my best to list and explain all of them.

## Table of contents

1. [Health related](#health-related)
2. [Auth related](#auth-related)
3. [Group related](#group-related)
4. [Role related](#role-related)
5. [Coupon related](#coupon-related)
6. [Transaction related](#transaction-related)
7. [Daily Check-in related](#daily-check-in-related)
8. [Coin related](#coin-related)
9. [Tag related](#tag-related)
10. [Course related](#course-related)
11. [Category related](#category-related)
12. [Tutor related](#tutor-related)
13. [Management related](#management-related)
14. [Search related](#search-related)
15. [Activity related](#activity-related)

--------

## health related

### /health

test if the backend stillllll alive.

### Param

None

### Request

```bash 
curl -X 'GET' \
  'http://localhost:8080/health/' \
  -H 'accept: application/json'
```

### Response

```json
{
  "status": "ok"
}
```

## Auth related

### `/auth/verify_and_issue`

Verify external token and issue new JWT token. This endpoint is used for initial authentication and token issuance.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/auth/verify_and_issue' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <external_token>'
```

### Response

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "global_roles": ["user"]
}
```

### `/auth/refresh`

Refresh JWT token. This endpoint is used to get a new token without re-authenticating.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/auth/refresh' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>'
```

### Response

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "global_roles": ["user"]
}
```

### `/auth/logout`

Logout and invalidate the current JWT token.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/auth/logout' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>'
```

### Response

```json
true
```

### Notes

1. All endpoints require proper authentication headers
2. The JWT token should be included in the Authorization header as a Bearer token
3. The system uses a blacklist mechanism for invalidated tokens
4. User data includes:
   - uid: Unique identifier
   - email: User's email address
   - full_name: User's full name (optional)
   - avatar_uri: User's avatar URL (optional, defaults to a generic avatar)

## Group related

### `/group/create`

Create a new group. This endpoint requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| name | string | Group name |
| description | string | Group description |
| banner_uri | string | Group banner image URI |
| icon_uri | string | Group icon image URI |
| view_scope | string | Group view scope (public/private) |
| tags | int array | tags id |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/group/create' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>' \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "My Group",
    "description": "Group description",
    "banner_uri": "https://example.com/banner.jpg",
    "icon_uri": "https://example.com/icon.jpg",
    "view_scope": "public",
    "tags": ["0", "1"]
  }'
```

### Response

```json
{
  "id": 1,
  "name": "My Group",
  "description": "Group description",
  "owner": "user_uid",
  "banner_uri": "https://example.com/banner.jpg",
  "icon_uri": "https://example.com/icon.jpg",
  "view_scope": "public",
  "tags": ["tag1", "tag2"]
}
```

### `/group/me`

Get all groups that the current user belongs to.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| group_global | boolean | Include global groups (optional) |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/group/me?group_global=false' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>'
```

### Response

```json
{
  "groups": [
    {
      "id": 1,
      "name": "My Group",
      "description": "Group description",
      "owner": "user_uid",
      "banner_uri": "https://example.com/banner.jpg",
      "icon_uri": "https://example.com/icon.jpg",
      "view_scope": "public",
      "tags": ["tag1", "tag2"],
      "roles": [
        {
          "id": 4,
          "name": "admin"
        }
      ]
    }
  ],
  "count": 1
}
```

### `/group/id/{group_id}`

Get group information by ID.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| group_id | integer | Group ID |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/group/id/1' \
  -H 'accept: application/json'
```

### Response

```json
{
  "id": 1,
  "name": "My Group",
  "description": "Group description",
  "owner": "user_uid",
  "banner_uri": "https://example.com/banner.jpg",
  "icon_uri": "https://example.com/icon.jpg",
  "view_scope": "public",
  "tags": ["tag1", "tag2"],
  "courses_count": 5
}
```

### `/group/update/{group_id}`

Update group information. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| group_id | integer | Group ID |
| name | string | New group name |
| description | string | New group description |
| banner_uri | string | New banner URI |
| icon_uri | string | New icon URI |
| view_scope | string | New view scope |
| tags | array | New tags |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/group/update/1' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>' \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "Updated Group Name",
    "description": "Updated description",
    "banner_uri": "https://example.com/new-banner.jpg",
    "icon_uri": "https://example.com/new-icon.jpg",
    "view_scope": "private",
    "tags": ["new-tag1", "new-tag2"]
  }'
```

### Response

```json
{
  "id": 1,
  "name": "Updated Group Name",
  "description": "Updated description",
  "owner": "user_uid",
  "banner_uri": "https://example.com/new-banner.jpg",
  "icon_uri": "https://example.com/new-icon.jpg",
  "view_scope": "private",
  "tags": ["new-tag1", "new-tag2"]
}
```

### `/group/{group_id}/image`

Upload an image to the group. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| group_id | integer | Group ID |
| image | file | Image file to upload |
| title | string | Image title (optional) |
| description | string | Image description (optional) |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/group/1/image' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>' \
  -F 'image=@/path/to/image.jpg' \
  -F 'title=My Image' \
  -F 'description=Image description'
```

### Response

```json
{
  "id": 1,
  "group_id": 1,
  "title": "My Image",
  "description": "Image description",
  "uri": "https://example.com/image.jpg",
  "created_at": "2024-03-29T12:00:00Z"
}
```

### `/group/{group_id}/members`

Get group members with optional role filtering.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| group_id | integer | Group ID |
| role_payload | integer/string | Role ID or name to filter (optional) |
| page | integer | Page number (default: 1) |
| items_per_page | integer | Items per page (default: 10) |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/group/1/members?role_payload=admin&page=1&items_per_page=10' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>'
```

### Response

```json
{
  "members": [
    {
      "uid": "user1_uid",
      "email": "user1@example.com",
      "full_name": "User One",
      "avatar_uri": "https://example.com/avatar1.jpg",
      "roles": [
        {
          "id": 4,
          "name": "admin"
        }
      ]
    }
  ],
  "count": 1
}
```

### `/group/{group_id}/member/add`

Add a new member to the group. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| group_id | integer | Group ID |
| target_uid | string | User ID to add |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/group/1/member/add' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>' \
  -H 'Content-Type: application/json' \
  -d '{
    "target_uid": "new_user_uid"
  }'
```

### Response

```json
true
```

### `/group/all`

Get all groups with pagination.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| page | integer | Page number (default: 1) |
| items_per_page | integer | Items per page (default: 10) |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/group/all?page=1&items_per_page=10' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>'
```

### Response

```json
{
  "groups": [
    {
      "id": 1,
      "name": "Group One",
      "description": "Description",
      "owner": "owner_uid",
      "banner_uri": "https://example.com/banner1.jpg",
      "icon_uri": "https://example.com/icon1.jpg",
      "view_scope": "public",
      "tags": ["tag1", "tag2"]
    }
  ],
  "count": 1
}
```

### Notes

1. Most group endpoints require authentication
2. Admin privileges are required for:
   - Creating groups
   - Updating groups
   - Managing group images
   - Adding/removing members
3. Group view scope can be either "public" or "private"
4. Group images are stored in Cloudflare R2
5. Group members can have multiple roles
6. Pagination is supported for endpoints that return lists
7. Group tags are used for categorization and filtering

## Role related

### `/roles/all`

Get all roles with their permissions. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/roles/all' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>'
```

### Response

```json
{
  "data": [
    {
      "role_id": 1,
      "name": "admin",
      "permissions": [
        {
          "permission_id": 1,
          "scope": "global",
          "action": "create",
          "edited_at": "2024-03-29T12:00:00Z",
          "description": "Create new resources"
        }
      ]
    }
  ]
}
```

### `/roles/{role_payload}/info`

Get detailed information about a role using either its ID or name.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| role_payload | integer/string | Role ID or role name |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/roles/admin/info' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>'
```

### Response

```json
{
  "name": "admin",
  "role_id": 1,
  "permissions": [
    {
      "permission_id": 1,
      "action": "create",
      "description": "Create new resources"
    }
  ]
}
```

### `/roles/grant`

Grant a role to a user in a group. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| target_uid | string | Target user ID |
| target_group_id | integer | Target group ID |
| role_payload | integer/string | Role ID or role name |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/roles/grant' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>' \
  -H 'Content-Type: application/json' \
  -d '{
    "target_uid": "user123",
    "target_group_id": 1,
    "role_payload": "admin"
  }'
```

### Response

```json
{
  "status": "success",
  "message": "Role granted successfully"
}
```

### `/roles/revoke`

Revoke a role from a user in a group. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| target_uid | string | Target user ID |
| target_group_id | integer | Target group ID |
| role_payload | integer/string | Role ID or role name |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/roles/revoke' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>' \
  -H 'Content-Type: application/json' \
  -d '{
    "target_uid": "user123",
    "target_group_id": 1,
    "role_payload": "admin"
  }'
```

### Response

```json
{
  "status": "success",
  "message": "Role revoked successfully"
}
```

### Notes

1. Role endpoints require proper authentication headers
2. Admin privileges are required for:
   - Viewing all roles
   - Granting roles
   - Revoking roles
3. Roles can be identified by either ID or name
4. Roles are associated with:
   - Users
   - Groups
   - Permissions
5. Common roles include:
   - admin: Full administrative access
   - moderator: Content moderation privileges
   - member: Basic access privileges
6. Role changes are logged for audit purposes
7. Role permissions can be:
   - Global: Applies across all groups
   - Group-specific: Applies only to a specific group
8. Role hierarchy is enforced:
   - Higher roles can manage lower roles
   - Lower roles cannot manage higher roles

## Coupon related

### `/coupon/{code}`

Get information for a specific coupon by its code.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| code | string | Coupon code |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/coupon/DISCOUNT50' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>'
```

### Response

```json
{
  "id": 1,
  "coupon_code": "DISCOUNT50",
  "discount_amount": 50,
  "valid_from": "2024-03-01T00:00:00Z",
  "valid_until": "2024-12-31T23:59:59Z",
  "max_uses": 100,
  "current_uses": 0,
  "is_active": true,
  "created_by": "admin123",
  "created_at": "2024-03-01T00:00:00Z",
  "updated_at": "2024-03-01T00:00:00Z"
}
```

### `/coupon/`

Create a new coupon. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| coupon_code | string | Unique coupon code |
| discount_amount | integer | Discount amount |
| valid_from | string | Start date (ISO format) |
| valid_until | string | End date (ISO format) |
| max_uses | integer | Maximum number of uses |
| is_active | boolean | Whether the coupon is active |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/coupon/' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>' \
  -H 'Content-Type: application/json' \
  -d '{
    "coupon_code": "SUMMER2024",
    "discount_amount": 30,
    "valid_from": "2024-06-01T00:00:00Z",
    "valid_until": "2024-08-31T23:59:59Z",
    "max_uses": 1000,
    "is_active": true
  }'
```

### Response

```json
{
  "id": 2,
  "coupon_code": "SUMMER2024",
  "discount_amount": 30,
  "valid_from": "2024-06-01T00:00:00Z",
  "valid_until": "2024-08-31T23:59:59Z",
  "max_uses": 1000,
  "current_uses": 0,
  "is_active": true,
  "created_by": "admin123",
  "created_at": "2024-03-29T12:00:00Z",
  "updated_at": "2024-03-29T12:00:00Z"
}
```

### `/coupon/`

Get all coupons with pagination. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| page | integer | Page number (default: 1) |
| items_per_page | integer | Items per page (default: 10) |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/coupon/?page=1&items_per_page=10' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>'
```

### Response

```json
{
  "data": [
    {
      "id": 1,
      "coupon_code": "DISCOUNT50",
      "discount_amount": 50,
      "valid_from": "2024-03-01T00:00:00Z",
      "valid_until": "2024-12-31T23:59:59Z",
      "max_uses": 100,
      "current_uses": 0,
      "is_active": true,
      "created_by": "admin123",
      "created_at": "2024-03-01T00:00:00Z",
      "updated_at": "2024-03-01T00:00:00Z"
    }
  ],
  "count": 1
}
```

### `/coupon/update/{code}`

Update an existing coupon. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| code | string | Coupon code to update |
| discount_amount | integer | New discount amount |
| valid_from | string | New start date (ISO format) |
| valid_until | string | New end date (ISO format) |
| max_uses | integer | New maximum number of uses |
| is_active | boolean | New active status |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/coupon/update/DISCOUNT50' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>' \
  -H 'Content-Type: application/json' \
  -d '{
    "discount_amount": 60,
    "valid_until": "2024-12-31T23:59:59Z",
    "max_uses": 200
  }'
```

### Response

```json
{
  "id": 1,
  "coupon_code": "DISCOUNT50",
  "discount_amount": 60,
  "valid_from": "2024-03-01T00:00:00Z",
  "valid_until": "2024-12-31T23:59:59Z",
  "max_uses": 200,
  "current_uses": 0,
  "is_active": true,
  "created_by": "admin123",
  "created_at": "2024-03-01T00:00:00Z",
  "updated_at": "2024-03-29T12:00:00Z"
}
```

### `/coupon/disable/{code}`

Disable a coupon. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| code | string | Coupon code to disable |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/coupon/disable/DISCOUNT50' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>'
```

### Response

```json
{
  "status": "success",
  "message": "Coupon disabled successfully"
}
```

### Notes

1. Coupon endpoints require proper authentication headers
2. Admin privileges are required for:
   - Creating coupons
   - Viewing all coupons
   - Updating coupons
   - Disabling coupons
3. Coupon codes must be unique
4. Coupons have:
   - Validity period (start and end dates)
   - Maximum usage limit
   - Current usage count
   - Active/inactive status
5. Coupon usage is tracked per user
6. Coupons can be:
   - Percentage-based discounts
   - Fixed amount discounts
7. Coupon validation checks:
   - Validity period
   - Usage limits
   - Active status
8. Coupon changes are logged for audit purposes

## Transaction related

### `/tx/list/{payload}`

List transactions for a specific user with pagination.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| payload | string | User ID or 'me' for current user |
| page | integer | Page number (default: 1) |
| items_per_page | integer | Items per page (default: 10) |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/tx/list/me?page=1&items_per_page=10' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>'
```

### Response

```json
{
  "data": [
    {
      "txid": "tx_123456",
      "from": "user123",
      "to": "course_unlock",
      "value": 100,
      "type": "course_purchase",
      "status": "completed",
      "created_at": "2024-03-29T12:00:00Z",
      "data": {
        "course_id": 1,
        "note": "Course purchase"
      }
    }
  ],
  "count": 1
}
```

### `/tx/id/{txid}`

Get detailed information about a specific transaction.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| txid | string | Transaction ID |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/tx/id/tx_123456' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>'
```

### Response

```json
{
  "txid": "tx_123456",
  "from": "user123",
  "to": "course_unlock",
  "value": 100,
  "type": "course_purchase",
  "status": "completed",
  "created_at": "2024-03-29T12:00:00Z",
  "data": {
    "course_id": 1,
    "note": "Course purchase"
  }
}
```

### Notes

1. Transaction endpoints require proper authentication headers
2. Access to transactions is restricted to:
   - The transaction participants (sender or recipient)
   - Users with admin privileges
3. Transaction types include:
   - Course purchases
   - Course unlocks
   - Refunds
   - Transfers
4. Transaction status can be:
   - Pending
   - Completed
   - Failed
   - Refunded
5. Transaction data includes:
   - Unique transaction ID
   - Sender and recipient information
   - Transaction amount
   - Transaction type
   - Status
   - Creation timestamp
   - Additional metadata
6. Pagination is supported for transaction lists
7. Transaction history is immutable
8. All transactions are logged for audit purposes

## Daily Check-in related

### `/daily_checkin/`

Perform daily check-in to receive rewards.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/daily_checkin/' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>'
```

### Response

```json
{
  "balance": 100,
  "this_month_checkin": [
    {
      "id": 1,
      "uid": "user123",
      "checkin_date": "2024-03-29T12:00:00Z"
    }
  ],
  "transaction_data": {
    "txid": "tx_123456",
    "from": "daily_checkin",
    "to": "user123",
    "value": 100,
    "type": "daily_checkin",
    "status": "completed",
    "created_at": "2024-03-29T12:00:00Z"
  }
}
```

### Notes

1. Daily check-in endpoint requires proper authentication headers
2. Users can check in once per day
3. Check-in rewards:
   - 100 coins per check-in
   - Rewards are added to user's balance
   - Transaction is recorded
4. Check-in restrictions:
   - One check-in per day
   - Check-in time is based on UTC
5. Check-in data includes:
   - User ID
   - Check-in date and time
   - Transaction details
6. Monthly check-in history is maintained
7. Failed check-ins are automatically reverted
8. Check-in rewards are non-refundable

## Coin related

### `/coin/balance/{payload}`

Get a user's coin balance.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| payload | string | User ID or 'me' for current user |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/coin/balance/me' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>'
```

### Response

```json
{
  "uid": "user123",
  "balance": 1000,
  "created_at": "2024-01-01T00:00:00Z",
  "updated_at": "2024-03-29T12:00:00Z"
}
```

### Notes

1. Coin balance endpoint requires proper authentication headers
2. Users can:
   - View their own balance using 'me' as payload
   - View other users' balances with proper permissions
3. Balance information includes:
   - User ID
   - Current balance
   - Creation timestamp
   - Last update timestamp
4. Balance updates occur when:
   - Daily check-in rewards are claimed
   - Course purchases are made
   - Refunds are processed
5. Balance cannot be negative
6. Balance changes are logged in transaction history
7. Balance queries are rate-limited
8. Balance data is cached for performance

## Tag related

### `/tags/all`

Get all tags with pagination. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| page | integer | Page number (default: 1) |
| items_per_page | integer | Items per page (default: 10) |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/tags/all?page=1&items_per_page=10' \
  -H 'accept: application/json'
```

### Response

```json
{
  "data": [
    {
      "id": 1,
      "name": "Programming",
      "description": "Programming related courses",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-03-29T12:00:00Z"
    }
  ],
  "count": 1
}
```

### `/tags/search/{search_payload}`

Search for tags by name or description.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| search_payload | string | Search term |
| page | integer | Page number (default: 1) |
| items_per_page | integer | Items per page (default: 10) |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/tags/search/program?page=1&items_per_page=10' \
  -H 'accept: application/json'
```

### Response

```json
{
  "data": [
    {
      "id": 1,
      "name": "Programming",
      "description": "Programming related courses",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-03-29T12:00:00Z"
    }
  ],
  "count": 1
}
```

### `/tags/{tag_id}`

Get tag information by ID.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| tag_id | string | Tag ID |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/tags/1' \
  -H 'accept: application/json'
```

### Response

```json
{
  "id": 1,
  "name": "Programming",
  "description": "Programming related courses",
  "created_at": "2024-01-01T00:00:00Z",
  "updated_at": "2024-03-29T12:00:00Z"
}
```

### `/tags/{tag_id}/update`

Update tag information. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| tag_id | string | Tag ID |
| name | string | New tag name |
| description | string | New tag description |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/tags/1/update' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>' \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "Coding",
    "description": "Coding and programming related courses"
  }'
```

### Response

```json
{
  "id": 1,
  "name": "Coding",
  "description": "Coding and programming related courses",
  "created_at": "2024-01-01T00:00:00Z",
  "updated_at": "2024-03-29T12:00:00Z"
}
```

### `/tags/create`

Create a new tag. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| name | string | Tag name |
| description | string | Tag description |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/tags/create' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>' \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "Design",
    "description": "Design related courses"
  }'
```

### Response

```json
{
  "id": 2,
  "name": "Design",
  "description": "Design related courses",
  "created_at": "2024-03-29T12:00:00Z",
  "updated_at": "2024-03-29T12:00:00Z"
}
```

### `/tags/{tag_id}`

Delete a tag. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| tag_id | integer | Tag ID |

### Request

```bash
curl -X 'DELETE' \
  'http://localhost:8080/tags/1' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>'
```

### Response

```json
true
```

### Notes

1. Tag endpoints require proper authentication headers for admin operations
2. Admin privileges are required for:
   - Creating tags
   - Updating tags
   - Deleting tags
3. Tag names must be unique
4. Tags can be:
   - Associated with courses
   - Used for filtering and categorization
5. Tag operations are logged for audit purposes
6. Tag deletion is restricted if:
   - Tag is associated with courses
   - Tag is in use by other resources
7. Tag search supports:
   - Partial matches
   - Case-insensitive search
   - Name and description fields
8. Tag data includes:
   - Unique identifier
   - Name
   - Description
   - Creation timestamp
   - Last update timestamp

## Course related

### `/courses/count`

Get the total number of courses available in the system.

### Param

None

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/courses/count' \
  -H 'accept: application/json'
```

### Response

```json
42
```

### `/courses/all`

Get a paginated list of all courses, optionally filtered by category.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| page | integer | Page number (default: 1) |
| items_per_page | integer | Items per page (default: 10) |
| category_id | integer | Optional category ID to filter courses |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/courses/all?page=1&items_per_page=10&category_id=1' \
  -H 'accept: application/json'
```

### Response

```json
{
  "data": [
    {
      "id": 1,
      "name": "Course Name",
      "description": "Course Description",
      "banner_uri": "https://example.com/banner.jpg",
      "view_scope": "public",
      "group_id": 1,
      "tutors": [
        {
          "id": 1,
          "name": "Tutor Name"
        }
      ],
      "tags": [
        {
          "id": 1,
          "name": "Tag Name"
        }
      ],
      "category": {
        "id": 1,
        "name": "Category Name"
      }
    }
  ],
  "count": 1
}
```

### `/courses/create`

Create a new course in the system. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| name | string | Course name |
| view_scope | string | Course visibility (public/private) |
| group_id | integer | Associated group ID |
| description | string | Course description |
| banner_uri | string | Course banner image URI |
| tags | array | Optional list of tag IDs |
| tutors | array | Optional list of tutor IDs |
| category | integer | Optional category ID |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/courses/create' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>' \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "New Course",
    "view_scope": "public",
    "group_id": 1,
    "description": "Course description",
    "banner_uri": "https://example.com/banner.jpg",
    "tags": [1, 2],
    "tutors": [1, 2],
    "category": 1
  }'
```

### Response

```json
{
  "id": 1,
  "name": "New Course",
  "description": "Course description",
  "banner_uri": "https://example.com/banner.jpg",
  "view_scope": "public",
  "group_id": 1,
  "tutors": [
    {
      "id": 1,
      "name": "Tutor Name"
    }
  ],
  "tags": [
    {
      "id": 1,
      "name": "Tag Name"
    }
  ],
  "category": {
    "id": 1,
    "name": "Category Name"
  }
}
```

### `/courses/{course_id}/finish`

Mark a course as finished for the current user.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| course_id | integer | Course ID |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/courses/1/finish' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>'
```

### Response

```json
{
  "status": "success",
  "message": "Course marked as finished"
}
```

### `/courses/{course_id}/update`

Update course information. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| course_id | integer | Course ID |
| name | string | New course name |
| view_scope | string | New view scope |
| description | string | New description |
| banner_uri | string | New banner URI |
| tags | array | New tag IDs |
| tutors | array | New tutor IDs |
| category | integer | New category ID |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/courses/1/update' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>' \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "Updated Course Name",
    "view_scope": "private",
    "description": "Updated description",
    "banner_uri": "https://example.com/new-banner.jpg",
    "tags": [3, 4],
    "tutors": [3, 4],
    "category": 2
  }'
```

### Response

```json
{
  "id": 1,
  "name": "Updated Course Name",
  "description": "Updated description",
  "banner_uri": "https://example.com/new-banner.jpg",
  "view_scope": "private",
  "group_id": 1,
  "tutors": [
    {
      "id": 3,
      "name": "New Tutor Name"
    }
  ],
  "tags": [
    {
      "id": 3,
      "name": "New Tag Name"
    }
  ],
  "category": {
    "id": 2,
    "name": "New Category Name"
  }
}
```

### `/courses/{course_id}/info`

Get detailed information about a specific course.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header (optional) |
| course_id | integer | Course ID |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/courses/1/info' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>'
```

### Response

```json
{
  "id": 1,
  "name": "Course Name",
  "description": "Course Description",
  "banner_uri": "https://example.com/banner.jpg",
  "view_scope": "public",
  "group_id": 1,
  "tutors": [
    {
      "id": 1,
      "name": "Tutor Name"
    }
  ],
  "tags": [
    {
      "id": 1,
      "name": "Tag Name"
    }
  ],
  "category": {
    "id": 1,
    "name": "Category Name"
  },
  "is_unlocked": true,
  "progress": 75
}
```

### `/courses/search/{search_payload}`

Search for courses based on a search term.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| search_payload | string | Search term |
| page | integer | Page number (default: 1) |
| items_per_page | integer | Items per page (default: 10) |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/courses/search/programming?page=1&items_per_page=10' \
  -H 'accept: application/json'
```

### Response

```json
{
  "data": [
    {
      "id": 1,
      "name": "Programming Course",
      "description": "Learn programming",
      "banner_uri": "https://example.com/banner.jpg",
      "view_scope": "public",
      "group_id": 1,
      "tutors": [
        {
          "id": 1,
          "name": "Tutor Name"
        }
      ],
      "tags": [
        {
          "id": 1,
          "name": "Programming"
        }
      ],
      "category": {
        "id": 1,
        "name": "Technology"
      }
    }
  ],
  "count": 1
}
```

### `/courses/{course_id}/unlock`

Unlock a course for the current user. Can use a coupon code if provided.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| course_id | integer | Course ID |
| coupon_code | string | Optional coupon code |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/courses/1/unlock' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>' \
  -H 'Content-Type: application/json' \
  -d '{
    "coupon_code": "DISCOUNT50"
  }'
```

### Response

```json
{
  "status": "success",
  "message": "Course unlocked successfully",
  "used_coupon": true,
  "discount_amount": 50
}
```

### `/courses/unlocked/{payload}`

Get all unlocked courses for the current user.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| payload | string | User ID |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/courses/unlocked/user123' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>'
```

### Response

```json
{
  "courses": [
    {
      "id": 1,
      "name": "Course Name",
      "description": "Course Description",
      "banner_uri": "https://example.com/banner.jpg",
      "view_scope": "public",
      "group_id": 1,
      "tutors": [
        {
          "id": 1,
          "name": "Tutor Name"
        }
      ],
      "tags": [
        {
          "id": 1,
          "name": "Tag Name"
        }
      ],
      "category": {
        "id": 1,
        "name": "Category Name"
      },
      "progress": 75
    }
  ],
  "count": 1
}
```

### Notes

1. Course endpoints require proper authentication headers
2. Admin privileges are required for:
   - Creating courses
   - Updating courses
3. Course view scope can be either "public" or "private"
4. Course images are stored in Cloudflare R2
5. Courses can be associated with:
   - Multiple tutors
   - Multiple tags
   - One category
6. Pagination is supported for endpoints that return lists
7. Course unlocking can be done with or without a coupon code
8. Course progress is tracked per user
9. Search functionality supports partial matches in course names and descriptions

## Category related

### `/category/all`

Get all categories with pagination.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| page | integer | Page number (default: 1) |
| items_per_page | integer | Items per page (default: 10) |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/category/all?page=1&items_per_page=10' \
  -H 'accept: application/json'
```

### Response

```json
{
  "data": [
    {
      "id": 1,
      "name": "Programming",
      "description": "Programming related courses",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-03-29T12:00:00Z"
    }
  ],
  "count": 1
}
```

### `/category/create`

Create a new category. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| name | string | Category name |
| description | string | Category description |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/category/create' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>' \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "Design",
    "description": "Design related courses"
  }'
```

### Response

```json
{
  "id": 2,
  "name": "Design",
  "description": "Design related courses",
  "created_at": "2024-03-29T12:00:00Z",
  "updated_at": "2024-03-29T12:00:00Z"
}
```

### `/category/{category_id}/update`

Update category information. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| category_id | integer | Category ID |
| name | string | New category name |
| description | string | New category description |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/category/1/update' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>' \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "Coding",
    "description": "Coding and programming related courses"
  }'
```

### Response

```json
{
  "id": 1,
  "name": "Coding",
  "description": "Coding and programming related courses",
  "created_at": "2024-01-01T00:00:00Z",
  "updated_at": "2024-03-29T12:00:00Z"
}
```

### Notes

1. Category endpoints require proper authentication headers for admin operations
2. Admin privileges are required for:
   - Creating categories
   - Updating categories
3. Category names must be unique
4. Categories can be:
   - Associated with courses
   - Used for course organization
5. Category operations are logged for audit purposes
6. Category data includes:
   - Unique identifier
   - Name
   - Description
   - Creation timestamp
   - Last update timestamp

## Tutor related

### `/tutors/all`

Get all tutors with pagination.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| page | integer | Page number (default: 1) |
| items_per_page | integer | Items per page (default: 10) |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/tutors/all?page=1&items_per_page=10' \
  -H 'accept: application/json'
```

### Response

```json
{
  "data": [
    {
      "id": 1,
      "name": "John Doe",
      "description": "Experienced programming tutor",
      "avatar_uri": "https://example.com/avatar.jpg",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-03-29T12:00:00Z"
    }
  ],
  "count": 1
}
```

### `/tutors/create`

Create a new tutor. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| name | string | Tutor name |
| description | string | Tutor description |
| avatar_uri | string | Tutor avatar URI |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/tutors/create' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>' \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "Jane Smith",
    "description": "Expert in web development",
    "avatar_uri": "https://example.com/avatar.jpg"
  }'
```

### Response

```json
{
  "id": 2,
  "name": "Jane Smith",
  "description": "Expert in web development",
  "avatar_uri": "https://example.com/avatar.jpg",
  "created_at": "2024-03-29T12:00:00Z",
  "updated_at": "2024-03-29T12:00:00Z"
}
```

### `/tutors/{tutor_id}/update`

Update tutor information. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| tutor_id | integer | Tutor ID |
| name | string | New tutor name |
| description | string | New tutor description |
| avatar_uri | string | New avatar URI |

### Request

```bash
curl -X 'POST' \
  'http://localhost:8080/tutors/1/update' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>' \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "John Smith",
    "description": "Senior programming tutor",
    "avatar_uri": "https://example.com/new-avatar.jpg"
  }'
```

### Response

```json
{
  "id": 1,
  "name": "John Smith",
  "description": "Senior programming tutor",
  "avatar_uri": "https://example.com/new-avatar.jpg",
  "created_at": "2024-01-01T00:00:00Z",
  "updated_at": "2024-03-29T12:00:00Z"
}
```

### Notes

1. Tutor endpoints require proper authentication headers for admin operations
2. Admin privileges are required for:
   - Creating tutors
   - Updating tutors
3. Tutor names must be unique
4. Tutors can be:
   - Associated with multiple courses
   - Have multiple specializations
5. Tutor operations are logged for audit purposes
6. Tutor data includes:
   - Unique identifier
   - Name
   - Description
   - Avatar URI
   - Creation timestamp
   - Last update timestamp

## Management related

### `/management/users`

Get all users with pagination. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |
| page | integer | Page number (default: 1) |
| items_per_page | integer | Items per page (default: 10) |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/management/users?page=1&items_per_page=10' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>'
```

### Response

```json
{
  "data": [
    {
      "uid": "user123",
      "email": "user@example.com",
      "full_name": "User Name",
      "avatar_uri": "https://example.com/avatar.jpg",
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-03-29T12:00:00Z",
      "roles": ["user"]
    }
  ],
  "count": 1
}
```

### `/management/roles`

Get all roles and their permissions. Requires admin privileges.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| Authorization | string | Bearer token in header |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/management/roles' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer <jwt_token>'
```

### Response

```json
{
  "data": [
    {
      "role_id": 1,
      "name": "admin",
      "permissions": [
        {
          "permission_id": 1,
          "scope": "global",
          "action": "create",
          "description": "Create new resources"
        }
      ]
    }
  ]
}
```

### Notes

1. Management endpoints require admin privileges
2. Management operations include:
   - User management
   - Role management
   - Permission management
3. All management operations are logged for audit purposes
4. Management data includes:
   - User information
   - Role assignments
   - Permission settings
5. Management endpoints are:
   - Restricted to admin users
   - Used for system administration
   - Integrated with user authentication

## Search related

### `/search/global`

Perform a global search across all resources.

### Param

| Param Name | Type | Annotation |
|------------|------|------------|
| q | string | Search query |
| page | integer | Page number (default: 1) |
| items_per_page | integer | Items per page (default: 10) |

### Request

```bash
curl -X 'GET' \
  'http://localhost:8080/search/global?q=programming&page=1&items_per_page=10' \
  -H 'accept: application/json'
```

### Response

```json
{
  "data": {
    "courses": [
      {
        "id": 1,
        "name": "Programming Course",
        "description": "Learn programming",
        "banner_uri": "https://example.com/banner.jpg"
      }
    ],
    "tutors": [
      {
        "id": 1,
        "name": "John Doe",
        "description": "Programming tutor"
      }
    ],
    "tags": [
      {
        "id": 1,
        "name": "Programming",
        "description": "Programming related"
      }
    ]
  },
  "count": {
    "courses": 1,
    "tutors": 1,
    "tags": 1
  }
}
```

### Notes

1. Search endpoints are publicly accessible
2. Search functionality includes:
   - Global search across all resources
   - Pagination support
   - Relevance-based sorting
3. Search results include:
   - Courses
   - Tutors
   - Tags
4. Search parameters:
   - Query string
   - Page number
   - Items per page
5. Search results are:
   - Sorted by relevance
   - Limited to public content
   - Cached for performance

## Activity related

### `/activity/content_view`