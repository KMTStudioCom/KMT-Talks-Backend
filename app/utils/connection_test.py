import redis

from app.utils.supabase import *
from app.utils.logger import logger
from app.utils.cloudflare import r2
from app.utils.redis import redis_instance

from typing import List

from tabulate import tabulate

connection_test_logger = logger.getChild("connection_test")


# 自動化連線測試函數
def supabase_connection_test():

    connection_test_logger.info("======== Starting supabase connection test ========")
    # 紀錄測試結果
    results: List[List[str]] = []

    # 使用 globals() 遍歷所有變數
    for var_name, db_instance in globals().items():
        # 只測試符合 `{table_name}_db` 的變數
        if var_name.endswith("_db"):
            try:
                # 嘗試從資料表中進行簡單查詢
                db_instance.select("*").limit(1).execute()
                results.append([var_name, "Success"])
            except Exception as e:
                results.append([var_name, f"Failed: {str(e)}"])

    # 使用 tabulate 來展示結果
    table = tabulate(
        results, headers=["Database", "Connection Status"], tablefmt="grid"
    )
    print(table)


def cloudflare_r2_connection_test() -> bool:

    connection_test_logger.info(
        "======== Starting Cloudflare R2 connection test ========"
    )
    try:
        buckets = r2.test_connection()
        if buckets:
            connection_test_logger.info("Cloudflare R2 connection test success")
            return True

    except Exception as e:
        connection_test_logger.error(f"Cloudflare R2 connection test failed: {str(e)}")
        return False
    return False


def cloudflare_stream_connection_test() -> bool:

    return False


def redis_connection_test() -> bool:
    connection_test_logger.info("======== Starting Redis connection test ========")
    try:
        redis_instance.ping()
        connection_test_logger.info("Redis connection test success")
        return True
    except Exception as e:
        connection_test_logger.error(f"Redis connection test failed: {str(e)}")
        return False
