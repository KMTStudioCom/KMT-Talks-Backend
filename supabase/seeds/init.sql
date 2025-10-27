INSERT INTO
    "talks_dev"."permissions" (
        "id",
        "edited_at",
        "action",
        "scope",
        "description"
    )
VALUES
    (
        '1',
        '2024-01-01 00:00:00+00',
        'GROUP_VIEW',
        'group',
        null
    ),
    (
        '2',
        '2024-01-01 00:00:00+00',
        'UPDATE_COURSE_INFO',
        'group',
        null
    ),
    (
        '3',
        '2024-01-01 00:00:00+00',
        'UPLOAD_IMAGE',
        'group',
        null
    ),
    (
        '4',
        '2024-01-01 00:00:00+00',
        'TEST',
        'private',
        null
    ),
    (
        '5',
        '2024-01-01 00:00:00+00',
        'CREATE_COURSE',
        'group',
        null
    ),
    (
        '6',
        '2024-01-01 00:00:00+00',
        'CREATE_GROUP',
        'private',
        null
    ),
    (
        '7',
        '2024-01-01 00:00:00+00',
        'UPLOAD_VIDEO',
        'group',
        null
    ),
    (
        '8',
        '2024-01-01 00:00:00+00',
        'DELETE_COMMENT',
        'group',
        null
    ),
    (
        '9',
        '2024-01-01 00:00:00+00',
        'COMMENT',
        'user',
        null
    ),
    (
        '10',
        '2024-01-01 00:00:00+00',
        'LIKE',
        'user',
        null
    ),
    (
        '11',
        '2024-01-01 00:00:00+00',
        'GET_ROLES',
        'user',
        null
    ),
    (
        '12',
        '2024-01-01 00:00:00+00',
        'GRANT_ROLE',
        'group',
        null
    ),
    (
        '13',
        '2024-01-01 00:00:00+00',
        'UPDATE_CONTENT',
        'group',
        null
    ),
    (
        '14',
        '2024-01-01 00:00:00+00',
        'UPDATE_LANDING_PAGE',
        'private',
        null
    ),
    (
        '15',
        '2024-01-01 00:00:00+00',
        'USER_MANGEMENT',
        'private',
        null
    ),
    (
        '16',
        '2024-01-01 00:00:00+00',
        'QUERY_USER_BALANCE',
        'private',
        null
    ),
        (
        '17',
        '2024-01-01 00:00:00+00',
        'COUPON_MANAGEMENT',
        'private',
        null
    ),
    (
        '18',
        '2024-01-01 00:00:00+00',
        'VIEW_USER_COURSES',
        'private',
        null
    );

INSERT INTO
    "talks_dev"."roles" ("id", "edit_at", "name", "permission_scope")
VALUES
    ('1', '2024-01-01 00:00:00+00', 'view', 'public'),
    (
        '2',
        '2024-01-01 00:00:00+00',
        'GLOBAL_ADMIN',
        'private'
    ),
    ('3', '2024-01-01 00:00:00+00', 'EDITOR', 'group'),
    (
        '4',
        '2024-01-01 00:00:00+00',
        'GROUP_ADMIN',
        'group'
    ),
    (
        '5',
        '2024-01-01 00:00:00+00',
        'GROUP_OWNER',
        'group'
    );

INSERT INTO
    "talks_dev"."role_permission" ("edited_at", "permission_id", "role_id")
VALUES
    ('2024-01-01 00:00:00+00', '1', '1'),
    ('2024-01-01 00:00:00+00', '1', '4'),
    ('2024-01-01 00:00:00+00', '2', '4'),
    ('2024-01-01 00:00:00+00', '5', '2'),
    ('2024-01-01 00:00:00+00', '7', '3'),
    ('2024-01-01 00:00:00+00', '8', '3');

INSERT INTO
    "talks_dev"."user_info" (
        "created_at",
        "uid",
        "name",
        "user_metadata",
        "email",
        "full_name",
        "enable",
        "avatar_uri"
    )
VALUES
    (
        '2024-01-01 00:00:00+00',
        '00000000-0000-0000-0000-000000000000',
        'global',
        null,
        null,
        null,
        'false',
        null
    );

INSERT INTO
    "talks_dev"."groups" (
        "id",
        "created_at",
        "name",
        "description",
        "owner",
        "enable",
        "banner_uri",
        "icon_uri",
        "tags",
        "view_scope",
        "last_updated_at"
    )
VALUES
    (
        '0',
        '2024-01-01 00:00:00+00',
        'Global',
        '大頻道',
        '00000000-0000-0000-0000-000000000000',
        'true',
        'https://r2-dev.kmt.studio/talks-dev/0/mdqJ4y8cZhzWbPGrharF3E.webp',
        null,
        '["公開","KMT Studio","大頻道"]',
        'public',
        '2024-12-30 15:46:24.106727+00'
    ),
    (
        '1',
        '2024-01-01 00:00:00+00',
        'DEV_TEST',
        'TEST',
        '7888a56c-2e4b-4254-b273-ba76bbc573fa',
        'true',
        'https://r2-dev.kmt.studio/talks-dev/1/fshs7uGEefEVUWRi7QKdZS.webp',
        'https://r2-dev.kmt.studio/talks-dev/1/i4xGbJYUU7X6LjMXFuaYTx.webp',
        '["DEV","TEST"]',
        'public',
        '2024-01-01 00:00:00+00'
    );

INSERT INTO
    "talks_dev"."category_info" (
        "id",
        "created_at",
        "name",
        "description",
        "icon_uri"
    )
VALUES
    (
        '1',
        '2024-01-01 00:00:00+00',
        '程式設計',
        'Programming.',
        null
    ),
    (
        '2',
        '2024-01-01 00:00:00+00',
        '加密貨幣',
        'BTC, ETH',
        null
    ),
    (
        '3',
        '2024-01-01 00:00:00+00',
        '音樂製作',
        '一起玩音樂',
        null
    ),
    (
        '5',
        '2024-01-01 00:00:00+00',
        '影片剪輯',
        'video ',
        null
    ),
    (
        '6',
        '2024-01-01 00:00:00+00',
        '網頁設計',
        '',
        null
    ),
    (
        '7',
        '2024-01-01 00:00:00+00',
        '平面設計',
        '',
        null
    ),
    (
        '8',
        '2024-01-01 00:00:00+00',
        '3D 建模',
        '',
        null
    ),
    (
        '9',
        '2024-01-01 00:00:00+00',
        '遊戲開發',
        '',
        null
    ),
    (
        '10',
        '2024-01-01 00:00:00+00',
        '行銷',
        '',
        null
    );

INSERT INTO
    "talks_dev"."landing_page" ("id", "created_at", "data", "enable")
VALUES
    (
        '1',
        '2024-01-01 00:00:00+00',
        '[{
    "type": "manual",
    "title": "test",
    "courses": [],
    "description": ""
  },
  {
    "type": "random",
    "title": "隨機課程",
    "courses": [],
    "description": "",
    "max_courses": 10
  },
  {
    "type": "popular",
    "title": "熱門課程",
    "courses": [],
    "description": "🔥",
    "max_courses": 10
  }]',
        'False'
    );

INSERT INTO
    "talks_dev"."coupon" (
        "id",
        "created_at",
        "name",
        "coupon_type",
        "amount",
        "percentage",
        "valid_until",
        "valid_from",
        "coupon_code",
        "description",
        "max_usage",
        "per_user_limit",
        "is_active",
        "updated_at",
        "used_count",
        "deleted_at",
        "created_by",
        "target_course"
    )
VALUES
    (
        '1',
        '2025-03-24 10:03:44.148383+00',
        'TEST_EXACT_AMOUNT',
        'exact_amount',
        '100',
        null,
        '2026-03-31 10:02:47+00',
        '2025-03-24 10:03:44.148383+00',
        'TEST',
        null,
        '0',
        '0',
        'true',
        '2025-03-24 10:03:44.148383+00',
        '0',
        null,
        '7888a56c-2e4b-4254-b273-ba76bbc573fa',
        null
    );

INSERT INTO
    "talks_dev"."address_book" ("id", "created_at", "uid", "alias")
VALUES
    (
        '1',
        '2025-01-01 00:00:00.000000+00',
        '00000000-0000-0000-0000-000000000000',
        'daily_checkin'
    ),
        (
        '2',
        '2025-01-01 00:00:00.000000+00',
        '00000000-0000-0000-0000-000000000000',
        'course_unlock'
    );

-- INSERT INTO
--     "talks_dev"."user_roles" ("uid", "role_id", "created_at", "group_id", "id")
-- VALUES
--     -- No initial user roles data needed
--     ;