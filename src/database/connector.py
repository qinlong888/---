"""
数据库连接器模块
支持MySQL数据库连接、Schema获取、SQL执行
"""

import logging
from typing import List, Dict, Any, Optional
from contextlib import contextmanager

from config import DB_CONFIG

logger = logging.getLogger(__name__)


class DBConnector:
    """
    数据库连接器
    支持MySQL数据库连接、Schema获取、SQL执行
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
            )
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

    def execute_query(self, sql: str, params: Optional[tuple] = None) -> List[Dict[str, Any]]:
        """
        执行查询SQL

        Args:
            sql: SQL语句
            params: 参数

        Returns:
            List[Dict]: 查询结果
        """
        if not self.is_connected():
            raise RuntimeError("数据库未连接")

        try:
            with self._connection.cursor() as cursor:
                cursor.execute(sql, params)
                results = cursor.fetchall()
                return results

        except Exception as e:
            logger.error(f"SQL执行失败: {e}")
            raise

    def execute_update(self, sql: str, params: Optional[tuple] = None) -> int:
        """
        执行更新SQL

        Args:
            sql: SQL语句
            params: 参数

        Returns:
            int: 影响行数
        """
        if not self.is_connected():
            raise RuntimeError("数据库未连接")

        try:
            with self._connection.cursor() as cursor:
                affected = cursor.execute(sql, params)
                self._connection.commit()
                return affected

        except Exception as e:
            self._connection.rollback()
            logger.error(f"SQL更新失败: {e}")
            raise

    def get_tables(self) -> List[str]:
        """获取所有表名"""
        if not self.is_connected():
            raise RuntimeError("数据库未连接")

        try:
            with self._connection.cursor() as cursor:
                cursor.execute("SHOW TABLES")
                results = cursor.fetchall()
                table_key = f"Tables_in_{self.database}"
                return [row.get(table_key, list(row.values())[0]) for row in results]

        except Exception as e:
            logger.error(f"获取表名失败: {e}")
            raise

    def get_table_schema(self, table_name: str) -> List[Dict[str, Any]]:
        """
        获取表结构

        Args:
            table_name: 表名

        Returns:
            List[Dict]: 列信息列表
        """
        if not self.is_connected():
            raise RuntimeError("数据库未连接")

        try:
            with self._connection.cursor() as cursor:
                cursor.execute(f"DESCRIBE `{table_name}`")
                return cursor.fetchall()

        except Exception as e:
            logger.error(f"获取表结构失败: {e}")
            raise

    def get_table_sample(self, table_name: str, limit: int = 5) -> List[Dict[str, Any]]:
        """
        获取表样本数据

        Args:
            table_name: 表名
            limit: 返回行数

        Returns:
            List[Dict]: 样本数据
        """
        if not self.is_connected():
            raise RuntimeError("数据库未连接")

        try:
            with self._connection.cursor() as cursor:
                cursor.execute(f"SELECT * FROM `{table_name}` LIMIT %s", (limit,))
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
        if not self.is_connected():
            raise RuntimeError("数据库未连接")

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
                    col_info.append(f"  - {col_name} {col_type}{key_info}{extra}")

                schema_parts.append(f"表 {table}:\n" + "\n".join(col_info))

            return "\n\n".join(schema_parts)

        except Exception as e:
            logger.error(f"获取Schema信息失败: {e}")
            return ""

    @contextmanager
    def get_connection(self):
        """获取数据库连接的上下文管理器"""
        conn = None
        try:
            conn = self._connection or pymysql.connect(
                host=self.host,
                port=self.port,
                user=self.user,
                password=self.password,
                database=self.database if self.database else None,
                charset="utf8mb4",
                cursorclass=pymysql.cursors.DictCursor,
            )
            yield conn
        except Exception as e:
            logger.error(f"获取连接失败: {e}")
            raise
