"""
数据库连接器模块（v4.0 架构优化版）
支持MySQL数据库连接、Schema获取、SQL执行

v4.0 优化要点：
1. 自动重连机制：连接断开时自动尝试重新连接
2. 连接健康检查：执行查询前检查连接状态
3. 查询超时控制：防止长时间阻塞
4. Schema缓存：减少重复查询数据库元信息
5. 结构化错误处理：区分连接错误、查询错误、超时错误
"""

import logging
import time
from typing import List, Dict, Any, Optional
from contextlib import contextmanager
from functools import lru_cache

from config import DB_CONFIG

logger = logging.getLogger(__name__)

MAX_RECONNECT_ATTEMPTS = 3
RECONNECT_DELAY = 1
QUERY_TIMEOUT = 60
SCHEMA_CACHE_TTL = 300


class DBConnector:
    """
    数据库连接器
    支持MySQL数据库连接、Schema获取、SQL执行
    支持自动重连、连接健康检查和Schema缓存
    """

    def __init__(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        user: Optional[str] = None,
        password: Optional[str] = None,
        database: Optional[str] = None,
    ):
        self.host = host or DB_CONFIG["host"]
        self.port = port or DB_CONFIG["port"]
        self.user = user or DB_CONFIG["user"]
        self.password = password or DB_CONFIG["password"]
        self.database = database or DB_CONFIG["database"]
        self._connection = None
        self._schema_cache: Dict[str, Any] = {}
        self._schema_cache_time: float = 0

    def connect(self) -> bool:
        """
        连接数据库

        Returns:
            bool: 连接是否成功
        """
        try:
            import pymysql

            self._connection = pymysql.connect(
                host=self.host,
                port=self.port,
                user=self.user,
                password=self.password,
                database=self.database if self.database else None,
                charset="utf8mb4",
                cursorclass=pymysql.cursors.DictCursor,
                connect_timeout=10,
                read_timeout=QUERY_TIMEOUT,
                write_timeout=30,
            )
            self._invalidate_schema_cache()
            logger.info(f"数据库连接成功: {self.host}:{self.port}/{self.database}")
            return True

        except ImportError:
            logger.error("pymysql未安装，请运行: pip install pymysql")
            return False
        except Exception as e:
            logger.error(f"数据库连接失败: {e}")
            self._connection = None
            return False

    def disconnect(self):
        """断开数据库连接"""
        if self._connection:
            try:
                self._connection.close()
            except Exception:
                pass
            self._connection = None
            self._invalidate_schema_cache()
            logger.info("数据库连接已断开")

    def is_connected(self) -> bool:
        """检查是否已连接"""
        if self._connection is None:
            return False
        try:
            self._connection.ping(reconnect=True)
            return True
        except Exception:
            self._connection = None
            return False

    def _ensure_connection(self) -> bool:
        """
        确保数据库连接可用，断开时自动重连

        Returns:
            bool: 连接是否可用
        """
        if self.is_connected():
            return True

        logger.warning("数据库连接断开，尝试重新连接...")

        for attempt in range(MAX_RECONNECT_ATTEMPTS):
            try:
                if self.connect():
                    logger.info(f"重连成功 (第{attempt + 1}次尝试)")
                    return True
            except Exception as e:
                logger.error(f"重连失败 (第{attempt + 1}次): {e}")

            if attempt < MAX_RECONNECT_ATTEMPTS - 1:
                time.sleep(RECONNECT_DELAY)

        logger.error(f"重连失败，已尝试{MAX_RECONNECT_ATTEMPTS}次")
        return False

    def _invalidate_schema_cache(self):
        """使Schema缓存失效"""
        self._schema_cache = {}
        self._schema_cache_time = 0

    def _is_schema_cache_valid(self) -> bool:
        """检查Schema缓存是否有效"""
        if not self._schema_cache:
            return False
        return (time.time() - self._schema_cache_time) < SCHEMA_CACHE_TTL

    def execute_query(
        self, sql: str, params: Optional[tuple] = None
    ) -> List[Dict[str, Any]]:
        """
        执行查询SQL（带自动重连和超时控制）

        Args:
            sql: SQL语句
            params: 参数

        Returns:
            List[Dict]: 查询结果

        Raises:
            RuntimeError: 数据库未连接且重连失败
            TimeoutError: 查询超时
        """
        if not self._ensure_connection():
            raise RuntimeError("数据库未连接，重连失败")

        start_time = time.time()
        try:
            with self._connection.cursor() as cursor:
                cursor.execute(sql, params)
                results = cursor.fetchall()

                elapsed = time.time() - start_time
                if elapsed > 5:
                    logger.warning(f"慢查询 ({elapsed:.2f}s): {sql[:200]}")

                return results
        except Exception as e:
            elapsed = time.time() - start_time
            error_str = str(e)

            if elapsed >= QUERY_TIMEOUT:
                logger.error(f"查询超时 ({elapsed:.2f}s): {sql[:200]}")
                raise TimeoutError(f"查询超时 ({elapsed:.1f}s)，请优化查询条件")

            logger.error(f"SQL执行失败 ({elapsed:.2f}s): {e}")
            self._connection = None
            raise

    def execute_update(
        self, sql: str, params: Optional[tuple] = None
    ) -> int:
        """
        执行更新SQL

        Args:
            sql: SQL语句
            params: 参数

        Returns:
            int: 影响行数
        """
        if not self._ensure_connection():
            raise RuntimeError("数据库未连接，重连失败")

        try:
            with self._connection.cursor() as cursor:
                affected = cursor.execute(sql, params)
                self._connection.commit()
                return affected
        except Exception as e:
            try:
                self._connection.rollback()
            except Exception:
                pass
            logger.error(f"SQL更新失败: {e}")
            self._connection = None
            raise

    def get_tables(self) -> List[str]:
        """获取所有表名（带缓存）"""
        if self._is_schema_cache_valid() and "_tables" in self._schema_cache:
            return self._schema_cache["_tables"]

        if not self._ensure_connection():
            raise RuntimeError("数据库未连接，重连失败")

        try:
            with self._connection.cursor() as cursor:
                cursor.execute("SHOW TABLES")
                results = cursor.fetchall()
                table_key = f"Tables_in_{self.database}"
                tables = [
                    row.get(table_key, list(row.values())[0]) for row in results
                ]
                self._schema_cache["_tables"] = tables
                self._schema_cache_time = time.time()
                return tables
        except Exception as e:
            logger.error(f"获取表名失败: {e}")
            raise

    def get_table_schema(self, table_name: str) -> List[Dict[str, Any]]:
        """
        获取表结构（带缓存）

        Args:
            table_name: 表名

        Returns:
            List[Dict]: 列信息列表
        """
        cache_key = f"_schema_{table_name}"
        if self._is_schema_cache_valid() and cache_key in self._schema_cache:
            return self._schema_cache[cache_key]

        if not self._ensure_connection():
            raise RuntimeError("数据库未连接，重连失败")

        try:
            with self._connection.cursor() as cursor:
                cursor.execute(f"DESCRIBE `{table_name}`")
                result = cursor.fetchall()
                self._schema_cache[cache_key] = result
                self._schema_cache_time = time.time()
                return result
        except Exception as e:
            logger.error(f"获取表结构失败: {e}")
            raise

    def get_table_sample(
        self, table_name: str, limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        获取表样本数据

        Args:
            table_name: 表名
            limit: 返回行数

        Returns:
            List[Dict]: 样本数据
        """
        if not self._ensure_connection():
            raise RuntimeError("数据库未连接，重连失败")

        try:
            with self._connection.cursor() as cursor:
                cursor.execute(
                    f"SELECT * FROM `{table_name}` LIMIT %s", (limit,)
                )
                return cursor.fetchall()
        except Exception as e:
            logger.error(f"获取样本数据失败: {e}")
            raise

    def get_full_schema_info(self) -> str:
        """
        获取完整的数据库Schema信息（用于NL2SQL提示词）

        Returns:
            str: 格式化的Schema信息
        """
        if not self._ensure_connection():
            raise RuntimeError("数据库未连接，重连失败")

        try:
            tables = self.get_tables()
            schema_parts = []

            for table in tables:
                columns = self.get_table_schema(table)
                col_info = []
                for col in columns:
                    col_name = col.get("Field", "")
                    col_type = col.get("Type", "")
                    col_key = col.get("Key", "")
                    col_comment = col.get("Comment", "")
                    extra = f" ({col_comment})" if col_comment else ""
                    key_info = f" [{col_key}]" if col_key else ""
                    col_info.append(
                        f"  - {col_name} {col_type}{key_info}{extra}"
                    )

                schema_parts.append(f"表 {table}:\n" + "\n".join(col_info))

            return "\n\n".join(schema_parts)

        except Exception as e:
            logger.error(f"获取Schema信息失败: {e}")
            return ""

    @contextmanager
    def get_connection(self):
        """获取数据库连接的上下文管理器"""
        try:
            import pymysql

            conn = self._connection or pymysql.connect(
                host=self.host,
                port=self.port,
                user=self.user,
                password=self.password,
                database=self.database if self.database else None,
                charset="utf8mb4",
                cursorclass=pymysql.cursors.DictCursor,
                connect_timeout=10,
            )
            yield conn
        except Exception as e:
            logger.error(f"获取连接失败: {e}")
            raise
