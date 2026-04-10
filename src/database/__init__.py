"""
src/database - 数据库连接模块
支持MySQL数据库连接和自然语言转SQL
"""

from .connector import DBConnector

__all__ = ["DBConnector"]