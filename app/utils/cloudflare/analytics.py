import requests
from datetime import date
import hmac
import hashlib
import time
import base64
import json
import asyncio
from gql import gql, Client
from gql.transport.requests import RequestsHTTPTransport

from app.utils.config import config
from app.utils.logger import logger
from app.utils.supabase import contents_db

from app.utils import errors as general_errors

analytics_logger = logger.getChild("analytics")


def get_all_content_view_mins(start_date: date, end_date: date):
    """
    取回指定區間（含 start_date，不含 end_date）內
    每支影片每天的 minutesViewed。

    回傳格式：
    [
        {"date": "2025-04-01", "uid": "123abc", "minutesViewed": 42},
        {"date": "2025-04-01", "uid": "456def", "minutesViewed": 17},
        ...
    ]
    """
    API_TOKEN = config.CLOUDFLARE_STREAM_API_KEY
    ACCOUNT_TAG = config.CLOUDFLARE_ACCOUNT_ID

    # -------- 參數整理 --------
    if isinstance(start_date, date):
        start_date = start_date.strftime("%Y-%m-%d")
    if isinstance(end_date, date):
        end_date = end_date.strftime("%Y-%m-%d")

    transport = RequestsHTTPTransport(
        url="https://api.cloudflare.com/client/v4/graphql",
        headers={"Authorization": f"Bearer {API_TOKEN}"},
        timeout=30,
        use_json=True,
    )
    client = Client(transport=transport, fetch_schema_from_transport=False)

    # -------- GraphQL query（含分頁條件）--------
    QUERY = gql(
        """
  query StreamMinutesByDayPage(
    $accountTag: String!,
    $start: Date!, $end: Date!,
    $limit: Int!,
    $dateAfter: Date, $uidAfter: String
  ) {
    viewer {
      accounts(filter: {accountTag: $accountTag}) {
        streamMinutesViewedAdaptiveGroups(
          filter: {
            date_geq: $start,
            date_lt:  $end,
            date_gt:  $dateAfter,
            uid_gt:   $uidAfter
          },
          orderBy: [
            date_ASC,   # ← 直接用 date_ASC
            uid_ASC     # ← 以及 uid_ASC
          ],
          limit: $limit
        ) {
          dimensions { date uid }
          sum { minutesViewed }
        }
      }
    }
  }
    """
    )

    page_size = 1000
    vars_ = {
        "accountTag": ACCOUNT_TAG,
        "start": start_date,
        "end": end_date,
        "limit": page_size,
        "dateAfter": None,
        "uidAfter": None,
    }

    # -------- 逐頁撈取 --------
    rows = []  # 收集「日期 × UID」明細
    try:
        while True:
            resp = client.execute(QUERY, variable_values=vars_)
            groups = resp["viewer"]["accounts"][0]["streamMinutesViewedAdaptiveGroups"]

            if not groups:
                break

            # 直接把明細塞進 rows
            rows.extend(
                {
                    "date": g["dimensions"]["date"],
                    "uid": g["dimensions"]["uid"],
                    "minutesViewed": g["sum"]["minutesViewed"],
                }
                for g in groups
            )

            # 下一頁游標
            last_dims = groups[-1]["dimensions"]
            vars_["dateAfter"] = last_dims["date"]
            vars_["uidAfter"] = last_dims["uid"]

            if len(groups) < page_size:
                break  # 已撈完
    except Exception as e:
        analytics_logger.error(f"Error fetching view data: {e}")
        raise general_errors.AnalyticsQueryError from e

    # -------- 組成回傳結果（可依需要排序）--------
    rows.sort(key=lambda r: (r["date"], r["uid"]))  # 依日期→UID 遞增
    return rows
