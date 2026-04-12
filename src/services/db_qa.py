"""
数据库问答服务模块（v5.0 系统性优化版）
基于NL2SQL的数据库自然语言查询

v5.0 优化要点：
1. 统一异常体系：使用 AppError 异常层次，区分用户提示与开发日志
2. 结构化日志：使用 StructuredLogger，支持上下文注入和请求追踪
3. 统一引擎调用：_call_engine / _stream_call_engine 消除所有 isinstance 判断
4. 智能表检测：基于语义相似度的多级匹配 + 兜底机制
5. SQL精准性：优化提示词策略，强化Schema约束
6. 流式渲染优化：增量输出思考过程，减少UI卡顿
7. 错误处理增强：全局异常捕获与结构化错误信息
"""

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Optional, Any, Generator, Tuple

from config import CHAT_CONFIG
from src.database.connector import DBConnector
from src.utils.model_helper import get_model_manager
from src.core.exceptions import (
    AppError,
    DBConnectionError,
    DBQueryError,
    DBTimeoutError,
    DBSchemaError,
    LLMNotLoadedError,
    LLMCallError,
    LLMTimeoutError,
    LLMParseError,
    SQLExtractionError,
    SQLSafetyError,
    SQLExecutionError,
    VerificationError,
)
from src.core.logger import get_logger
from src.core.constants import Generation, CacheTTL, Database, LLM as LLMConst, SemanticMapping

logger = get_logger("db_qa")


class DBQAService:
    """数据库问答服务"""

    MAX_HISTORY = 10
    QUERY_TIMEOUT = 120
    SCHEMA_CACHE_TTL = 300
    CONTEXT_WINDOW = 4096
    MAX_PROBE_TABLES = 5
    MIN_RELEVANCE_SCORE = 0.3

    def __init__(self):
        self.db_connector: Optional[DBConnector] = None
        self.conversation_history: List[Dict] = []
        self._schema_cache: Optional[str] = None
        self._schema_cache_time: float = 0
        self._schema_tables: Optional[List[str]] = None
        self._table_stats: Dict[str, Dict] = {}
        self._probe_cache: Dict[str, str] = {}

    def connect_db(
        self,
        host: str,
        port: int,
        user: str,
        password: str,
        database: str,
    ) -> bool:
        """
        连接数据库

        Args:
            host: 主机地址
            port: 端口号
            user: 用户名
            password: 密码
            database: 数据库名

        Returns:
            bool: 连接是否成功
        """
        try:
            self.db_connector = DBConnector(
                host=host, port=port, user=user,
                password=password, database=database,
            )
            success = self.db_connector.connect()
            if success:
                self.conversation_history = []
                self._invalidate_schema_cache()
            return success
        except Exception as e:
            logger.error("数据库连接失败", error=e)
            self.db_connector = None
            return False

    def is_connected(self) -> bool:
        """检查数据库是否已连接"""
        return self.db_connector is not None and self.db_connector.is_connected()

    def disconnect(self):
        """断开数据库连接"""
        if self.db_connector:
            self.db_connector.disconnect()
            self.db_connector = None
            self.conversation_history = []
            self._invalidate_schema_cache()

    def get_tables(self) -> List[str]:
        """获取数据库表列表"""
        if not self.is_connected():
            return []
        try:
            return self.db_connector.get_tables()
        except Exception:
            return []

    def clear_history(self):
        """清空对话历史"""
        self.conversation_history = []
        self._probe_cache = {}

    def _invalidate_schema_cache(self):
        """使Schema缓存失效"""
        self._schema_cache = None
        self._schema_cache_time = 0
        self._schema_tables = None
        self._table_stats = {}
        self._probe_cache = {}

    def _get_schema_info(self) -> str:
        """获取Schema信息（带缓存）"""
        now = time.time()
        if self._schema_cache and (now - self._schema_cache_time) < self.SCHEMA_CACHE_TTL:
            return self._schema_cache

        try:
            self._schema_cache = self._build_detailed_schema_info()
            self._schema_cache_time = now
            return self._schema_cache
        except Exception as e:
            logger.error("获取Schema信息失败", error=e)
            return ""

    def _build_detailed_schema_info(self, max_length: int = 50000) -> str:
        """构建详细的Schema信息（含字段类型、外键关系、示例数据、行数统计）"""
        schema_info = []
        try:
            tables = self.db_connector.get_tables()
            self._schema_tables = tables

            for table in tables:
                columns = self.db_connector.get_table_schema(table)
                schema_info.append(f"## 表: `{table}`")

                if columns:
                    schema_info.append("| 字段名 | 类型 | Key |")
                    schema_info.append("|--------|------|-----|")
                    for col in columns:
                        col_name = col.get("Field", "")
                        col_type = col.get("Type", "")
                        col_key = col.get("Key", "")
                        schema_info.append(f"| `{col_name}` | {col_type} | {col_key} |")

                try:
                    count_result = self.db_connector.execute_query(
                        f"SELECT COUNT(*) as cnt FROM `{table}`"
                    )
                    row_count = count_result[0].get("cnt", 0) if count_result else 0
                    self._table_stats[table] = {"row_count": row_count}
                    schema_info.append(f"\n**行数**: {row_count}")
                except Exception:
                    pass

                try:
                    sample_results = self.db_connector.get_table_sample(table, limit=2)
                    if sample_results and len(sample_results) > 0:
                        schema_info.append("\n**示例数据:**")
                        sample_str = json.dumps(
                            sample_results, ensure_ascii=False, default=str
                        )
                        if len(sample_str) > 800:
                            sample_str = sample_str[:800] + "..."
                        schema_info.append(f"```json\n{sample_str}\n```")
                except Exception:
                    pass

                schema_info.append("---")

                if len("\n".join(schema_info)) > max_length:
                    schema_info.append("\n[Schema信息已截断，数据库表过多]")
                    break

        except Exception as e:
            logger.error("构建Schema信息失败", error=e)
            return self.db_connector.get_full_schema_info() if self.is_connected() else ""

        return "\n".join(schema_info)

    def _detect_relevant_tables(self, question: str) -> List[str]:
        """
        基于问题关键词检测可能相关的表（多级匹配 + 语义映射 + LLM辅助 + 兜底机制）

        检测策略（按优先级）：
        1. 精确匹配：表名完整出现在问题中
        2. 语义映射：中文关键词→英文同义词，匹配表名/列名
        3. 子词匹配：表名拆分后的子词出现在问题中
        4. 列名语义匹配：表中列名通过语义映射匹配
        5. 低优先级降权：act_hi_/log_/tmp_等前缀表降权
        6. 核心表加权：包含核心业务关键词的表加权
        7. LLM辅助：当关键词匹配不足时，用LLM分析表名选择最相关的表
        8. 兜底机制：优先返回核心业务表

        Args:
            question: 用户问题

        Returns:
            List[str]: 相关表名列表（按相关性排序）
        """
        if not self._schema_tables:
            logger.warning("表检测: Schema表列表为空")
            return []

        question_lower = question.lower()
        en_keywords = self._extract_semantic_keywords(question)
        scored_tables = []

        for table in self._schema_tables:
            score = 0.0
            table_lower = table.lower()

            if table_lower in question_lower:
                score += 5.0

            table_parts = re.split(r'[_\s]', table_lower)
            for part in table_parts:
                if len(part) > 2 and part in question_lower:
                    score += 3.0
                elif len(part) > 2 and part[:4] in question_lower:
                    score += 1.5

            for en_word in en_keywords:
                for part in table_parts:
                    if part == en_word:
                        score += 6.0
                    elif len(part) > 2 and part.startswith(en_word):
                        score += 4.0
                    elif len(en_word) > 2 and part.endswith(en_word):
                        score += 4.0
                    elif len(en_word) > 3 and en_word in part:
                        score += 2.5

            try:
                columns = self.db_connector.get_table_schema(table)
                col_name_list = []
                for col in columns:
                    col_name = col.get("Field", "").lower()
                    col_name_list.append(col_name)
                    col_parts = re.split(r'[_\s]', col_name)
                    for part in col_parts:
                        if len(part) > 2 and part in question_lower:
                            score += 1.0
                        if part in en_keywords:
                            score += 2.0
            except Exception:
                col_name_list = []

            for prefix in SemanticMapping.LOW_PRIORITY_PREFIXES:
                if table_lower.startswith(prefix):
                    score *= 0.3
                    break

            for indicator in SemanticMapping.CORE_TABLE_INDICATORS:
                if indicator in table_parts:
                    score += 1.5
                    break

            stats = self._table_stats.get(table, {})
            row_count = stats.get("row_count", 0)
            if row_count > 0:
                score += 0.5

            scored_tables.append((table, score))

        scored_tables.sort(key=lambda x: x[1], reverse=True)

        tables_with_score = [t[0] for t in scored_tables if t[1] > 0]

        if tables_with_score:
            top_score = scored_tables[0][1] if scored_tables else 0
            if top_score >= 4.0:
                logger.info("表检测: 语义匹配成功", matched_count=len(tables_with_score), top_tables=tables_with_score[:5], top_scores=[round(t[1], 2) for t in scored_tables[:5]])
                return tables_with_score

        model_manager = get_model_manager()
        engine = model_manager.get_current_engine()
        if engine and engine.is_loaded() and len(self._schema_tables) > 0:
            llm_tables = self._llm_select_tables(engine, question, self._schema_tables)
            if llm_tables:
                logger.info("表检测: LLM辅助选择成功", selected_tables=llm_tables)
                for t in llm_tables:
                    if t not in tables_with_score:
                        tables_with_score.append(t)
                if tables_with_score:
                    return tables_with_score

        all_tables = [t[0] for t in scored_tables]
        core_tables = [t for t in all_tables if self._is_core_business_table(t)]
        non_core_with_data = []
        for table in all_tables:
            if table in core_tables:
                continue
            stats = self._table_stats.get(table, {})
            row_count = stats.get("row_count", 0)
            if row_count > 0:
                non_core_with_data.append(table)

        fallback = (core_tables + non_core_with_data)[:self.MAX_PROBE_TABLES] if (core_tables or non_core_with_data) else all_tables[:self.MAX_PROBE_TABLES]
        logger.info("表检测: 使用兜底机制", fallback_count=len(fallback), core_count=len(core_tables))
        return fallback

    def _llm_select_tables(
        self,
        engine,
        question: str,
        all_tables: List[str],
    ) -> List[str]:
        """
        使用LLM辅助选择与问题最相关的表

        当关键词匹配得分不足时，将所有表名提交给LLM，
        让其根据语义理解选择最相关的表。

        Args:
            engine: LLM引擎实例
            question: 用户问题
            all_tables: 所有可用表名列表

        Returns:
            List[str]: LLM选择的表名列表
        """
        if not all_tables:
            return []

        tables_str = "\n".join(f"- {t}" for t in all_tables)

        system_prompt = (
            "你是一个数据库专家。根据用户的问题，从给定的表名列表中选择最相关的表。"
            "只返回最相关的表名，用逗号分隔，不要返回其他任何内容。"
            "优先选择核心业务表（如用户表、订单表），避免选择日志表、历史表、临时表。"
            "最多选择5个表。"
        )

        user_prompt = f"数据库中的表：\n{tables_str}\n\n用户问题：{question}\n\n请选择最相关的表："

        try:
            result = self._call_engine(
                engine,
                messages=[{"role": "user", "content": user_prompt}],
                system_prompt=system_prompt,
                max_tokens=256,
                temperature=0.0,
            )

            if not result:
                return []

            selected = []
            for part in re.split(r'[,，\n\s]+', result.strip()):
                clean = part.strip().strip('`"\'').lower()
                for table in all_tables:
                    if table.lower() == clean:
                        selected.append(table)
                        break

            return selected[:self.MAX_PROBE_TABLES]

        except Exception as e:
            logger.warning("LLM辅助表选择失败", error=e)
            return []

    def _extract_semantic_keywords(self, question: str) -> List[str]:
        """
        从中文问题中提取英文语义关键词

        通过 SemanticMapping.CN_TO_EN 词典将中文关键词映射为英文同义词，
        同时提取问题中已有的英文单词。

        Args:
            question: 用户问题

        Returns:
            List[str]: 英文关键词列表（去重）
        """
        en_keywords = set()

        for cn_word, en_words in SemanticMapping.CN_TO_EN.items():
            if cn_word in question:
                en_keywords.update(en_words)

        en_in_question = re.findall(r'[a-zA-Z]{2,}', question)
        en_keywords.update(w.lower() for w in en_in_question)

        return list(en_keywords)

    def _is_core_business_table(self, table_name: str) -> bool:
        """
        判断表是否为核心业务表

        核心业务表的特征：
        - 表名包含核心业务关键词（user/order/product等）
        - 不以低优先级前缀开头（act_hi_/log_/tmp_等）

        Args:
            table_name: 表名

        Returns:
            bool: 是否为核心业务表
        """
        table_lower = table_name.lower()

        for prefix in SemanticMapping.LOW_PRIORITY_PREFIXES:
            if table_lower.startswith(prefix):
                return False

        table_parts = re.split(r'[_\s]', table_lower)
        for indicator in SemanticMapping.CORE_TABLE_INDICATORS:
            if indicator in table_parts:
                return True

        return False

    def _probe_table_data(self, table: str, question: str) -> str:
        """
        对表进行试探性数据分析

        Args:
            table: 表名
            question: 用户问题

        Returns:
            str: 试探分析结果
        """
        cache_key = f"{table}_{hash(question[:50])}"
        if cache_key in self._probe_cache:
            return self._probe_cache[cache_key]

        probe_info = []
        probe_info.append(f"### 表 `{table}` 试探性分析")
        probe_info.append(f"**分析时间**: {time.strftime('%H:%M:%S')}")
        probe_info.append("")

        try:
            columns = self.db_connector.get_table_schema(table)
            text_cols = []
            num_cols = []
            date_cols = []

            for col in columns:
                col_type = col.get("Type", "").lower()
                col_name = col.get("Field", "")
                if any(t in col_type for t in ["varchar", "text", "char"]):
                    text_cols.append(col_name)
                elif any(t in col_type for t in ["int", "float", "double", "decimal", "bigint"]):
                    num_cols.append(col_name)
                elif any(t in col_type for t in ["date", "datetime", "timestamp"]):
                    date_cols.append(col_name)

            probe_info.append("**字段分类**:")
            probe_info.append(f"- 数值型字段: {', '.join(num_cols[:10]) if num_cols else '无'}")
            probe_info.append(f"- 文本型字段: {', '.join(text_cols[:10]) if text_cols else '无'}")
            probe_info.append(f"- 日期型字段: {', '.join(date_cols[:5]) if date_cols else '无'}")
            probe_info.append("")

            if num_cols:
                probe_info.append("**数值统计**:")
                for col in num_cols[:5]:
                    try:
                        stats = self.db_connector.execute_query(
                            f"SELECT MIN(`{col}`) as min_val, MAX(`{col}`) as max_val, "
                            f"AVG(`{col}`) as avg_val, COUNT(`{col}`) as cnt FROM `{table}`"
                        )
                        if stats and stats[0].get("cnt", 0) > 0:
                            stat = stats[0]
                            probe_info.append(
                                f"  - `{col}`: MIN={stat.get('min_val')}, "
                                f"MAX={stat.get('max_val')}, AVG={stat.get('avg_val', 0):.2f}"
                            )
                    except Exception as e:
                        probe_info.append(f"  - `{col}`: 统计失败 ({str(e)[:50]})")
                probe_info.append("")

            if text_cols:
                probe_info.append("**文本值域**:")
                for col in text_cols[:3]:
                    try:
                        distinct = self.db_connector.execute_query(
                            f"SELECT DISTINCT `{col}` FROM `{table}` LIMIT 10"
                        )
                        if distinct:
                            values = [str(row.get(col, "")) for row in distinct if row.get(col)]
                            probe_info.append(f"  - `{col}`: {', '.join(values[:10])}")
                    except Exception as e:
                        probe_info.append(f"  - `{col}`: 查询失败 ({str(e)[:50]})")
                probe_info.append("")

            if date_cols:
                probe_info.append("**日期范围**:")
                for col in date_cols[:2]:
                    try:
                        date_range = self.db_connector.execute_query(
                            f"SELECT MIN(`{col}`) as min_date, MAX(`{col}`) as max_date FROM `{table}`"
                        )
                        if date_range and date_range[0].get("min_date"):
                            probe_info.append(
                                f"  - `{col}`: {date_range[0]['min_date']} ~ {date_range[0]['max_date']}"
                            )
                    except Exception as e:
                        probe_info.append(f"  - `{col}`: 查询失败 ({str(e)[:50]})")
                probe_info.append("")

            row_count = self._table_stats.get(table, {}).get("row_count", 0)
            probe_info.append(f"**总行数**: {row_count}")

        except Exception as e:
            logger.error("试探分析失败", table=table, error=e)
            probe_info.append(f"分析失败: {str(e)}")

        result = "\n".join(probe_info)
        self._probe_cache[cache_key] = result
        return result

    def _parallel_probe_tables(
        self,
        tables: List[str],
        question: str,
        max_workers: int = 3,
    ) -> Dict[str, str]:
        """
        并行执行多表试探查询

        使用线程池并发执行试探查询，减少总等待时间。
        数据库查询是 I/O 密集型操作，适合并行化。

        Args:
            tables: 待试探的表名列表
            question: 用户问题
            max_workers: 最大并发线程数，默认3

        Returns:
            Dict[str, str]: 表名 -> 试探结果的映射
        """
        if not tables:
            return {}

        if len(tables) == 1:
            return {tables[0]: self._probe_table_data(tables[0], question)}

        results = {}
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_map = {
                executor.submit(self._probe_table_data, table, question): table
                for table in tables
            }

            for future in as_completed(future_map):
                table = future_map[future]
                try:
                    results[table] = future.result(timeout=30)
                except Exception as e:
                    logger.error("并行试探查询失败", table=table, error=e)
                    results[table] = f"### 表 `{table}` 试探性分析\n分析失败: {str(e)[:100]}"

        logger.info("并行试探查询完成", table_count=len(tables), success_count=sum(1 for v in results.values() if "分析失败" not in v))
        return results

    def _call_engine(self, engine, messages: List[Dict], system_prompt: str, **kwargs) -> str:
        """
        统一引擎调用（非流式），自动处理不同引擎的返回值类型

        Args:
            engine: LLM引擎实例
            messages: 消息列表
            system_prompt: 系统提示词
            **kwargs: 其他参数

        Returns:
            str: 模型输出的文本内容
        """
        try:
            result = engine.chat(
                messages=messages,
                system_prompt=system_prompt,
                max_tokens=kwargs.get("max_tokens", 512),
                temperature=kwargs.get("temperature", 0.1),
            )

            if isinstance(result, tuple):
                if len(result) >= 2:
                    return result[1] if result[1] else str(result[0])
                return str(result[0]) if result else ""
            return str(result) if result else ""
        except Exception as e:
            logger.error("引擎调用失败", error=e)
            raise LLMCallError(detail=str(e))

    def _stream_call_engine(
        self,
        engine,
        messages: List[Dict],
        system_prompt: str,
        **kwargs
    ) -> Generator[Tuple[str, str], None, None]:
        """
        统一流式引擎调用，自动处理不同引擎的返回值类型

        Args:
            engine: LLM引擎实例
            messages: 消息列表
            system_prompt: 系统提示词
            **kwargs: 其他参数

        Yields:
            tuple: (reasoning_delta, content_delta)
        """
        try:
            stream_result = engine.stream_chat(
                messages=messages,
                system_prompt=system_prompt,
                max_tokens=kwargs.get("max_tokens", 1024),
                temperature=kwargs.get("temperature", 0.1),
                top_p=kwargs.get("top_p", 0.9),
            )

            for chunk in stream_result:
                if isinstance(chunk, tuple):
                    reasoning_delta = chunk[0] if len(chunk) > 0 else ""
                    content_delta = chunk[1] if len(chunk) > 1 else ""
                    yield (str(reasoning_delta or ""), str(content_delta or ""))
                else:
                    yield ("", str(chunk or ""))
        except Exception as e:
            logger.error("流式引擎调用失败", error=e)
            yield ("", "")

    def _validate_table_relevance(
        self, engine, table: str, question: str, probe_data: str, **kwargs
    ) -> Tuple[bool, float, str]:
        """
        验证表与用户问题的相关性

        Args:
            engine: LLM引擎
            table: 表名
            question: 用户问题
            probe_data: 试探数据

        Returns:
            Tuple[bool, float, str]: (是否相关, 相关性分数, 分析说明)
        """
        validate_prompt = f"""请分析以下数据表是否与用户问题相关。

## 用户问题
{question}

## 表名
{table}

## 表数据试探分析
{probe_data[:1500]}

## 分析要求
1. 判断该表是否包含回答用户问题所需的数据
2. 评估表中的字段是否与问题关键词匹配
3. 检查数据值域是否可能包含用户关心的信息

请以JSON格式回复：
{{
    "is_relevant": true/false,
    "relevance_score": 0.0-1.0,
    "matching_fields": ["字段1", "字段2"],
    "analysis": "简要分析该表与问题的相关性",
    "reason": "如果相关，说明可以提供什么数据；如果不相关，说明原因"
}}

只输出JSON，不要其他内容。"""

        result = self._call_engine(
            engine,
            messages=[{"role": "user", "content": validate_prompt}],
            system_prompt="你是一个数据分析专家，负责判断数据表与用户问题的相关性。请客观分析，给出准确的判断。",
            max_tokens=512,
            temperature=0.1,
        )

        if not result:
            return True, 0.5, "无法验证，默认认为相关"

        try:
            json_match = re.search(r'\{[\s\S]*\}', result)
            if json_match:
                parsed = json.loads(json_match.group())
                is_relevant = parsed.get("is_relevant", False)
                relevance_score = parsed.get("relevance_score", 0.0)
                analysis = parsed.get("analysis", "")
                return bool(is_relevant), float(relevance_score), analysis
        except (json.JSONDecodeError, ValueError) as e:
            logger.warning("解析表相关性验证结果失败", table=table, error=e)

        return True, 0.5, "无法验证，默认认为相关"

    def _build_context_from_history(self, question: str) -> str:
        """
        从历史对话构建上下文信息

        优化策略：
        1. 基于关键词相关性过滤历史对话
        2. 按相关性排序，优先包含最相关的对话
        3. 严格控制上下文窗口大小

        Args:
            question: 当前问题

        Returns:
            str: 上下文信息
        """
        if not self.conversation_history:
            return ""

        question_lower = question.lower()
        question_words = set(re.findall(r'[a-zA-Z\u4e00-\u9fff]{2,}', question_lower))

        scored_history = []
        for conv in self.conversation_history:
            score = 0.0
            hist_q = conv.get("question", "").lower()
            hist_sql = conv.get("sql", "").lower()
            hist_answer = conv.get("answer", "").lower()

            for word in question_words:
                if word in hist_q:
                    score += 3.0
                if word in hist_sql:
                    score += 2.0
                if word in hist_answer:
                    score += 1.0

            scored_history.append((conv, score))

        scored_history.sort(key=lambda x: x[1], reverse=True)

        context_parts = []
        context_parts.append("## 历史对话上下文")
        context_parts.append("以下是之前的相关对话记录，请参考这些信息来理解当前问题：")
        context_parts.append("")

        total_length = 0
        included_count = 0
        max_context_items = 5

        for conv, score in scored_history:
            if score <= 0 and included_count >= 2:
                continue
            if included_count >= max_context_items:
                break

            conv_text = f"### 对话\n"
            conv_text += f"**用户问题**: {conv['question']}\n"
            conv_text += f"**执行的SQL**: {conv['sql'][:300]}{'...' if len(conv['sql']) > 300 else ''}\n"
            if conv.get('answer'):
                answer_preview = conv['answer'][:200] + "..." if len(conv['answer']) > 200 else conv['answer']
                conv_text += f"**回答摘要**: {answer_preview}\n"
            conv_text += "\n"

            if total_length + len(conv_text) > self.CONTEXT_WINDOW:
                break

            context_parts.append(conv_text)
            total_length += len(conv_text)
            included_count += 1

        if included_count == 0:
            return ""

        context_parts.append("---")
        context_parts.append("请结合以上历史对话理解当前问题。如果当前问题涉及之前讨论的内容，请保持回答的一致性。")

        logger.info("上下文记忆: 构建完成", included_count=included_count, total_length=total_length)
        return "\n".join(context_parts)

    def stream_query(
        self,
        question: str,
        enhanced_mode: bool = False,
        **kwargs
    ) -> Generator[dict, None, None]:
        """
        流式数据库问答查询

        Args:
            question: 自然语言问题
            enhanced_mode: 是否启用增强验证模式
            **kwargs: 其他生成参数

        Yields:
            dict: 流式事件 {type, data}
        """
        if not self.is_connected():
            yield {"type": "error", "data": DBConnectionError.user_message}
            return

        model_manager = get_model_manager()
        engine = model_manager.get_current_engine()
        if engine is None or not engine.is_loaded():
            logger.warning("LLM模型未加载")
            yield {"type": "error", "data": LLMNotLoadedError.user_message}
            return

        try:
            schema_info = self._get_schema_info()
            if not schema_info:
                logger.error("无法获取数据库Schema信息")
                yield {"type": "error", "data": DBSchemaError.user_message}
                return

            relevant_tables = self._detect_relevant_tables(question)

            if enhanced_mode:
                yield from self._stream_enhanced_query(
                    engine, schema_info, question, relevant_tables, **kwargs
                )
            else:
                yield from self._stream_normal_query(
                    engine, schema_info, question, relevant_tables, **kwargs
                )

        except AppError as e:
            logger.error("流式查询业务异常", error=e, error_code=e.error_code, question=question)
            yield {"type": "error", "data": e.user_message}
        except Exception as e:
            logger.error("流式查询未预期异常", error=e, question=question)
            yield {"type": "error", "data": f"查询失败: {str(e)}"}

    def _stream_generate_sql(
        self,
        engine,
        schema_info: str,
        question: str,
        relevant_tables: List[str],
        feedback: str = "",
        probe_data: str = "",
        history_context: str = "",
        **kwargs
    ) -> Generator[dict, None, None]:
        """
        流式生成SQL

        Args:
            engine: LLM引擎
            schema_info: Schema信息
            question: 用户问题
            relevant_tables: 相关表列表
            feedback: 修正反馈（重试时使用）
            probe_data: 试探数据
            history_context: 历史上下文
            **kwargs: 生成参数

        Yields:
            dict: 流式事件
        """
        prompt = self._build_nl2sql_prompt(schema_info, question, relevant_tables, history_context)
        if probe_data:
            prompt = f"{probe_data}\n\n{prompt}"
        if feedback:
            prompt += f"\n\n注意：之前的尝试验证失败，请根据以下反馈修正SQL：\n{feedback}"

        system_prompt = self._build_nl2sql_system_prompt()

        reasoning_content = ""
        sql_result = ""

        for reasoning_delta, content_delta in self._stream_call_engine(
            engine,
            messages=[{"role": "user", "content": prompt}],
            system_prompt=system_prompt,
            max_tokens=kwargs.get("max_tokens", 1024),
            temperature=0.1,
            top_p=0.9,
        ):
            if reasoning_delta:
                reasoning_content += reasoning_delta
                yield {"type": "thinking", "data": reasoning_content}
            if content_delta:
                sql_result += content_delta

        sql = self._extract_sql(sql_result)
        if not sql:
            yield {"type": "error", "data": f"无法生成有效的SQL查询。\n\n模型输出:\n{sql_result}"}
            return

        safety_result = self._check_safe_sql(sql)
        if safety_result is not True:
            yield {"type": "error", "data": f"生成的SQL语句不安全，已被拦截:\n{safety_result}\n\nSQL: {sql}"}
            return

        yield {"type": "sql", "data": sql}

        try:
            results = self.db_connector.execute_query(sql)
            yield {"type": "results", "data": results}
        except Exception as e:
            yield {"type": "error", "data": f"SQL执行失败: {str(e)}\n\nSQL: {sql}"}
            return

        yield {"type": "sql_done", "data": {
            "sql": sql,
            "results": results,
            "reasoning_content": reasoning_content,
        }}

    def _stream_generate_answer(
        self,
        engine,
        question: str,
        sql: str,
        results: List[Dict],
        reasoning_prefix: str = "",
        extra_context: str = "",
        history_context: str = "",
        **kwargs
    ) -> Generator[dict, None, None]:
        """
        流式生成回答

        Args:
            engine: LLM引擎
            question: 用户问题
            sql: 执行的SQL
            results: 查询结果
            reasoning_prefix: 前置推理内容
            extra_context: 额外上下文
            history_context: 历史上下文
            **kwargs: 生成参数

        Yields:
            dict: 流式事件
        """
        answer_prompt = self._build_answer_prompt(question, sql, results, history_context)
        if extra_context:
            answer_prompt += f"\n\n{extra_context}"

        answer_system_prompt = self._build_answer_system_prompt()
        answer = ""
        answer_reasoning = ""

        for reasoning_delta, content_delta in self._stream_call_engine(
            engine,
            messages=[{"role": "user", "content": answer_prompt}],
            system_prompt=answer_system_prompt,
            max_tokens=kwargs.get("max_tokens", CHAT_CONFIG["max_tokens"]),
            temperature=kwargs.get("temperature", 0.3),
            top_p=kwargs.get("top_p", CHAT_CONFIG["top_p"]),
        ):
            if reasoning_delta:
                answer_reasoning += reasoning_delta
                full_reasoning = f"{reasoning_prefix}\n\n--- 回答推理 ---\n{answer_reasoning}" if reasoning_prefix else answer_reasoning
                yield {"type": "thinking", "data": full_reasoning}
            if content_delta:
                answer += content_delta
                yield {"type": "answer", "data": answer}

        final_reasoning = ""
        if reasoning_prefix and answer_reasoning:
            final_reasoning = f"{reasoning_prefix}\n\n--- 回答推理 ---\n{answer_reasoning}"
        elif answer_reasoning:
            final_reasoning = answer_reasoning
        else:
            final_reasoning = reasoning_prefix

        yield {"type": "answer_done", "data": {
            "answer": answer,
            "reasoning_content": final_reasoning,
        }}

    def _stream_normal_query(
        self,
        engine,
        schema_info: str,
        question: str,
        relevant_tables: List[str],
        **kwargs
    ) -> Generator[dict, None, None]:
        """流式普通查询模式（带上下文记忆）"""
        sql = ""
        results = []
        reasoning_content = ""

        history_context = self._build_context_from_history(question)

        for event in self._stream_generate_sql(
            engine, schema_info, question, relevant_tables,
            history_context=history_context, **kwargs
        ):
            if event["type"] == "thinking":
                reasoning_content = event["data"]
                yield event
            elif event["type"] == "sql_done":
                sql = event["data"]["sql"]
                results = event["data"]["results"]
                reasoning_content = event["data"]["reasoning_content"]
            else:
                yield event

        if not sql:
            return

        for event in self._stream_generate_answer(
            engine, question, sql, results,
            reasoning_prefix=reasoning_content,
            history_context=history_context, **kwargs
        ):
            if event["type"] == "answer_done":
                answer = event["data"]["answer"]
                reasoning_content = event["data"]["reasoning_content"]
            elif event["type"] == "answer":
                yield event
            elif event["type"] == "thinking":
                reasoning_content = event["data"]
                yield event

        self._save_conversation(question, sql, results, answer)

        yield {
            "type": "done",
            "data": {
                "sql": sql,
                "results": results,
                "answer": answer,
                "reasoning_content": reasoning_content,
            }
        }

    def _stream_enhanced_query(
        self,
        engine,
        schema_info: str,
        question: str,
        relevant_tables: List[str],
        **kwargs
    ) -> Generator[dict, None, None]:
        """
        流式增强验证模式查询

        流程：
        1. 数据试探：对相关表进行试探性分析
        2. 表相关性验证：基于试探数据判断表是否与问题相关
        3. 正向生成SQL → 执行 → 得到结果
        4. 反向验证：LLM详细检查结果是否正确回答问题
        5. 如果验证失败，根据反馈重新生成SQL（最多重试2次）
        6. 生成最终回答
        """
        max_retries = 2
        verification_info = []
        sql = ""
        results = []
        reasoning_content = ""

        history_context = self._build_context_from_history(question)

        probe_data = ""
        validated_tables = []

        yield {"type": "probe", "data": "🔍 开始数据试探分析..."}

        tables_to_probe = relevant_tables[:self.MAX_PROBE_TABLES] if relevant_tables else []

        if not tables_to_probe:
            yield {"type": "probe", "data": "⚠️ 未检测到明确的相关表，将基于Schema信息推断..."}
        else:
            yield {"type": "probe", "data": f"📊 检测到 {len(tables_to_probe)} 个候选表，开始并行试探性检索..."}

            probe_results = self._parallel_probe_tables(tables_to_probe, question)

            for table in tables_to_probe:
                probe = probe_results.get(table, "")
                if probe:
                    is_relevant, relevance_score, analysis = self._validate_table_relevance(
                        engine, table, question, probe, **kwargs
                    )

                    probe_data += f"\n{probe}\n"
                    probe_data += f"\n**相关性分析**: {analysis}\n"
                    probe_data += f"**相关性分数**: {relevance_score:.2f}\n"

                    if is_relevant and relevance_score >= self.MIN_RELEVANCE_SCORE:
                        validated_tables.append(table)
                        yield {"type": "probe", "data": f"✅ 表 `{table}` 验证通过 (相关性: {relevance_score:.0%})"}
                    else:
                        yield {"type": "probe", "data": f"⚠️ 表 `{table}` 相关性较低 (相关性: {relevance_score:.0%})，已排除"}

            if probe_data:
                probe_data = f"## 数据试探分析结果\n{probe_data}"

            if validated_tables:
                yield {"type": "probe", "data": f"📈 数据试探完成，{len(validated_tables)} 个表验证通过，开始生成SQL..."}
                relevant_tables = validated_tables
            else:
                yield {"type": "probe", "data": "⚠️ 所有候选表相关性均较低，将使用原始候选表继续..."}

        yield {"type": "thinking", "data": reasoning_content + "\n📝 开始生成SQL..."}

        for attempt in range(max_retries + 1):
            feedback = ""
            if attempt > 0 and verification_info:
                feedback = verification_info[-1].get("feedback", "")

            attempt_reasoning = ""
            attempt_sql = ""
            attempt_results = []

            for event in self._stream_generate_sql(
                engine, schema_info, question, relevant_tables,
                feedback=feedback, probe_data=probe_data,
                history_context=history_context, **kwargs
            ):
                if event["type"] == "thinking":
                    attempt_reasoning = event["data"]
                    reasoning_content = attempt_reasoning
                    yield event
                elif event["type"] == "sql_done":
                    attempt_sql = event["data"]["sql"]
                    attempt_results = event["data"]["results"]
                    reasoning_content = event["data"]["reasoning_content"]
                elif event["type"] == "error":
                    if attempt < max_retries and "SQL执行失败" in event.get("data", ""):
                        verification_info.append({
                            "attempt": attempt + 1,
                            "sql": attempt_sql,
                            "error": event["data"],
                            "feedback": event["data"],
                            "is_valid": False,
                            "verification_detail": "SQL执行失败，需要修正",
                        })
                        yield {"type": "verification", "data": verification_info}
                        break
                    yield event
                    return
                else:
                    yield event

            if not attempt_sql:
                return

            sql = attempt_sql
            results = attempt_results

            yield {"type": "thinking", "data": reasoning_content + f"\n🔍 开始第 {attempt + 1} 次验证..."}

            is_valid, verify_feedback, verify_detail = self._verify_result_detailed(
                engine, question, sql, results, probe_data, **kwargs
            )

            verification_info.append({
                "attempt": attempt + 1,
                "sql": sql,
                "results_count": len(results) if results else 0,
                "is_valid": is_valid,
                "feedback": verify_feedback,
                "verification_detail": verify_detail,
            })

            yield {"type": "verification", "data": verification_info}

            if is_valid:
                yield {"type": "thinking", "data": reasoning_content + "\n✅ 验证通过！"}
                break
            else:
                yield {"type": "thinking", "data": reasoning_content + f"\n❌ 验证未通过: {verify_feedback}"}

        extra_context = ""
        if verification_info:
            final_valid = verification_info[-1]['is_valid']
            extra_context = f"验证信息：经过{len(verification_info)}次尝试，最终验证{'通过' if final_valid else '未完全通过'}。"

        answer = ""
        for event in self._stream_generate_answer(
            engine, question, sql, results,
            reasoning_prefix=reasoning_content,
            extra_context=extra_context,
            history_context=history_context, **kwargs
        ):
            if event["type"] == "answer_done":
                answer = event["data"]["answer"]
                reasoning_content = event["data"]["reasoning_content"]
            elif event["type"] == "answer":
                yield event
            elif event["type"] == "thinking":
                reasoning_content = event["data"]
                yield event

        self._save_conversation(question, sql, results, answer)

        yield {
            "type": "done",
            "data": {
                "sql": sql,
                "results": results,
                "answer": answer,
                "reasoning_content": reasoning_content,
                "verification": verification_info,
            }
        }

    def _verify_result_detailed(
        self, engine, question: str, sql: str, results: List[Dict], probe_data: str = "", **kwargs
    ) -> tuple:
        """
        增强版反向验证：详细检查SQL结果是否正确回答了用户问题

        Args:
            engine: LLM引擎
            question: 用户问题
            sql: SQL语句
            results: 查询结果
            probe_data: 试探数据
            **kwargs: 其他参数

        Returns:
            tuple: (is_valid: bool, feedback: str, verification_detail: str)
        """
        if not results:
            return False, "查询结果为空，可能SQL条件过于严格或选错了表", "结果为空，无法验证"

        results_sample = json.dumps(
            results[:10] if results else [],
            ensure_ascii=False, default=str
        )

        verify_prompt = f"""请详细验证以下SQL查询结果是否正确回答了用户的问题。

## 用户问题
{question}

## 执行的SQL
{sql}

## 查询结果（前10条）
{results_sample}

## 数据试探信息
{probe_data[:1000] if probe_data else '无'}

## 验证步骤
请按以下步骤进行验证，并给出详细分析：

### 步骤1：问题意图分析
分析用户问题的核心意图是什么？用户想要获取什么信息？

### 步骤2：SQL正确性检查
- SQL是否正确理解了用户的问题意图？
- 选择的表是否正确？
- 选择的字段是否正确？
- WHERE条件是否合理？
- JOIN条件（如果有）是否正确？
- GROUP BY/ORDER BY是否合理？

### 步骤3：结果合理性检查
- 查询结果是否能够回答用户的问题？
- 结果数量是否合理？是否过多或过少？
- 数据值是否在合理范围内？
- 是否有明显的异常值？

### 步骤4：边界情况检查
- 是否考虑了NULL值？
- 是否考虑了数据去重？
- 是否考虑了排序需求？

请以JSON格式回复：
{{
    "question_intent": "用户问题的核心意图",
    "sql_analysis": "SQL正确性分析",
    "result_analysis": "结果合理性分析",
    "boundary_check": "边界情况检查结果",
    "is_valid": true/false,
    "confidence": 0.0-1.0,
    "feedback": "如果验证失败，说明具体问题所在和改进建议"
}}

只输出JSON，不要其他内容。"""

        result = self._call_engine(
            engine,
            messages=[{"role": "user", "content": verify_prompt}],
            system_prompt="你是一个SQL查询结果验证专家。请客观、详细地判断查询结果是否正确回答了用户问题。必须按照步骤逐一分析。",
            max_tokens=1024,
            temperature=0.1,
        )

        if not result:
            return True, "", "无法解析验证结果"

        try:
            json_match = re.search(r'\{[\s\S]*\}', result)
            if json_match:
                parsed = json.loads(json_match.group())
                is_valid = parsed.get("is_valid", False)
                feedback = parsed.get("feedback", "")
                confidence = parsed.get("confidence", 0.5)

                detail_parts = []
                if parsed.get("question_intent"):
                    detail_parts.append(f"**问题意图**: {parsed['question_intent']}")
                if parsed.get("sql_analysis"):
                    detail_parts.append(f"**SQL分析**: {parsed['sql_analysis']}")
                if parsed.get("result_analysis"):
                    detail_parts.append(f"**结果分析**: {parsed['result_analysis']}")
                if parsed.get("boundary_check"):
                    detail_parts.append(f"**边界检查**: {parsed['boundary_check']}")
                detail_parts.append(f"**置信度**: {confidence:.0%}")

                verification_detail = "\n\n".join(detail_parts)

                return bool(is_valid), feedback, verification_detail
        except (json.JSONDecodeError, ValueError) as e:
            logger.warning("解析验证结果失败", error=e)

        return True, "", "无法解析验证结果"

    def _save_conversation(self, question: str, sql: str, results: list, answer: str):
        """保存对话历史"""
        self.conversation_history.append({
            "question": question,
            "sql": sql,
            "results": results[:10] if results and len(results) > 10 else results,
            "answer": answer,
            "timestamp": time.time(),
        })
        if len(self.conversation_history) > self.MAX_HISTORY:
            self.conversation_history = self.conversation_history[-self.MAX_HISTORY:]

    @staticmethod
    def _build_nl2sql_system_prompt() -> str:
        """构建NL2SQL系统提示词"""
        return """你是一个专业的SQL专家。根据用户的自然语言问题和数据库Schema信息，生成正确的MySQL查询语句。

要求：
1. 只生成SELECT查询语句，绝对不要生成INSERT/UPDATE/DELETE/DROP/ALTER/CREATE/TRUNCATE等修改或DDL语句
2. SQL语句必须符合MySQL语法
3. 仔细分析表结构和字段类型，选择正确的表和字段
4. 如果问题涉及多个表的数据，使用合理的JOIN条件进行多表联合查询
5. 添加适当的WHERE条件过滤数据
6. 考虑NULL值的处理
7. 只输出SQL语句，用```sql和```包裹
8. 不要输出任何解释或说明文字
9. 如果有历史对话上下文，请参考之前的查询逻辑保持一致性
10. 优先使用数据试探分析中验证通过的表
11. 如果问题包含多个子问题，只生成一条SQL，使用合适的子查询或UNION来合并结果
12. 不要在SQL中使用中文破折号（—）作为注释"""

    def _build_nl2sql_prompt(
        self, schema_info: str, question: str, relevant_tables: List[str] = None, history_context: str = ""
    ) -> str:
        """构建NL2SQL提示词"""
        prompt_parts = []

        if history_context:
            prompt_parts.append(history_context)
            prompt_parts.append("")

        prompt_parts.append("## 数据库Schema信息")
        prompt_parts.append(schema_info)

        if relevant_tables:
            prompt_parts.append(f"\n## 验证通过的相关表\n以下表已通过数据试探验证，与问题高度相关，请优先使用：{', '.join(f'`{t}`' for t in relevant_tables[:5])}")

        prompt_parts.append(f"\n## 当前用户问题\n{question}")
        prompt_parts.append("\n请生成对应的MySQL SELECT查询语句。注意：只生成一条SQL，用```sql和```包裹。")

        return "\n".join(prompt_parts)

    @staticmethod
    def _build_answer_system_prompt() -> str:
        """构建回答系统提示词"""
        return """你是一个专业的数据分析助手。根据SQL查询结果，用简洁易懂的语言回答用户的问题。

要求：
1. 用自然语言回答，不要只列出数据
2. 适当进行数据分析和总结（如：最值、平均值、趋势等）
3. 如果数据为空，说明可能的原因
4. 回答要准确、简洁、有条理
5. 如果有历史对话上下文，请保持回答的一致性
6. 如果用户问题包含多个子问题，请逐一回答"""

    @staticmethod
    def _build_answer_prompt(question: str, sql: str, results: List[Dict], history_context: str = "") -> str:
        """构建回答提示词"""
        prompt_parts = []

        if history_context:
            prompt_parts.append(history_context)
            prompt_parts.append("")

        results_str = json.dumps(
            results[:50] if len(results) > 50 else results,
            ensure_ascii=False, default=str
        ) if results else "[]"

        prompt_parts.append(f"## 用户问题\n{question}")
        prompt_parts.append(f"\n## 执行的SQL\n{sql}")
        prompt_parts.append(f"\n## 查询结果\n{results_str}")
        prompt_parts.append("\n请根据查询结果回答用户的问题。")

        return "\n".join(prompt_parts)

    @staticmethod
    def _extract_sql(text: str) -> Optional[str]:
        """
        从模型输出中提取SQL语句

        Args:
            text: 模型输出文本

        Returns:
            Optional[str]: 提取的SQL语句，失败返回None
        """
        sql_pattern = r"```sql\s*(.*?)\s*```"
        matches = re.findall(sql_pattern, text, re.DOTALL | re.IGNORECASE)
        if matches:
            raw_sql = matches[0].strip()
            logger.debug("SQL提取: 从```sql代码块提取成功")
            return DBQAService._clean_sql(raw_sql)

        code_pattern = r"```\s*(.*?)\s*```"
        matches = re.findall(code_pattern, text, re.DOTALL)
        if matches:
            candidate = matches[0].strip()
            if candidate.upper().lstrip().startswith("SELECT"):
                logger.debug("SQL提取: 从通用代码块提取成功")
                return DBQAService._clean_sql(candidate)

        select_pattern = r"(SELECT\s.+?)(?:;|$)"
        matches = re.findall(select_pattern, text, re.DOTALL | re.IGNORECASE)
        if matches:
            logger.debug("SQL提取: 从SELECT正则提取成功")
            return DBQAService._clean_sql(matches[0])

        lines = text.split('\n')
        for line in lines:
            stripped = line.strip()
            if stripped.upper().startswith("SELECT") and len(stripped) > 15:
                logger.debug("SQL提取: 从单行SELECT提取成功")
                return DBQAService._clean_sql(stripped)

        logger.warning("SQL提取失败: 无法从模型输出中提取SQL", text_length=len(text))
        return None

    @staticmethod
    def _clean_sql(sql: str) -> str:
        """
        清理SQL语句

        Args:
            sql: 原始SQL语句

        Returns:
            str: 清理后的SQL语句
        """
        lines = sql.split('\n')
        cleaned_lines = []

        for line in lines:
            stripped = line.strip()
            if stripped.startswith('—') or stripped.startswith('--') or stripped.startswith('#'):
                continue
            if '—' in line:
                line = re.sub(r'—.*$', '', line)
            if '--' in line:
                line = re.sub(r'--.*$', '', line)
            if '#' in line:
                line = re.sub(r'#.*$', '', line)
            cleaned_lines.append(line)

        cleaned_sql = ' '.join(cleaned_lines)
        cleaned_sql = re.sub(r'\s+', ' ', cleaned_sql)

        if ';' in cleaned_sql:
            first_sql = cleaned_sql.split(';')[0].strip()
            return first_sql

        return cleaned_sql.strip()

    @staticmethod
    def _check_safe_sql(sql: str) -> Any:
        """
        SQL安全检查

        Args:
            sql: 待检查的SQL语句

        Returns:
            Any: True表示安全，字符串表示错误信息
        """
        sql_clean = sql.strip()
        sql_upper = sql_clean.upper()

        if not sql_upper.startswith("SELECT"):
            logger.warning("SQL安全检查未通过: 非SELECT语句", sql_prefix=sql_upper[:20])
            return SQLSafetyError.user_message

        dangerous_keywords = [
            "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE",
            "TRUNCATE", "GRANT", "REVOKE", "REPLACE", "MERGE",
            "CALL", "EXECUTE", "EXEC", "OUTFILE",
            "DUMPFILE", "LOAD DATA", "LOAD XML"
        ]

        for keyword in dangerous_keywords:
            pattern = r"\b" + re.escape(keyword) + r"\b"
            if re.search(pattern, sql_upper):
                logger.warning("SQL安全检查未通过: 危险关键字", keyword=keyword)
                return f"禁止使用 {keyword} 关键字"

        if re.search(r'\bINSERT\s+INTO\b', sql_upper):
            logger.warning("SQL安全检查未通过: INSERT INTO")
            return "禁止使用 INSERT INTO 语句"

        if sql_clean.count(";") > 1:
            logger.warning("SQL安全检查未通过: 多条SQL语句")
            return "禁止使用多条SQL语句"

        return True
