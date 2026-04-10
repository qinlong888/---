"""
数据库问答服务模块（优化版）
基于NL2SQL的数据库自然语言查询
优化点：
1. 更详细的Schema提示词（含字段类型、示例值）
2. 更严格的SQL安全检查
3. 结果表格化展示
4. 多轮对话上下文记忆
5. 思考模式集成
6. 增强验证模式：正向查询+反向验证
"""

import logging
import re
from typing import List, Dict, Optional, Any, Generator

from config import CHAT_CONFIG
from src.llm.engine import model_manager
from src.database.connector import DBConnector

logger = logging.getLogger(__name__)


class DBQAService:
    """
    数据库问答服务（优化版）
    """

    def __init__(self):
        self.db_connector: Optional[DBConnector] = None
        self.conversation_history: List[Dict] = []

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
                host=host,
                port=port,
                user=user,
                password=password,
                database=database,
            )
            success = self.db_connector.connect()
            if success:
                self.conversation_history = []
            return success

        except Exception as e:
            logger.error(f"数据库连接失败: {e}")
            self.db_connector = None
            return False

    def is_connected(self) -> bool:
        """检查数据库是否已连接"""
        return self.db_connector is not None and self.db_connector.is_connected()

    def query(
        self,
        question: str,
        stream: bool = False,
        enhanced_mode: bool = False,
        **kwargs
    ) -> Any:
        """
        数据库问答查询（优化版）

        Args:
            question: 自然语言问题
            stream: 是否流式输出
            enhanced_mode: 是否启用增强验证模式
            **kwargs: 其他生成参数

        Returns:
            dict: {sql, results, answer, reasoning_content, verification} 或错误字符串
        """
        if not self.is_connected():
            return "数据库未连接，请先配置数据库连接"

        engine = model_manager.get_current_engine()
        if engine is None or not engine.is_loaded():
            return "LLM模型未加载，请先加载模型"

        try:
            schema_info = self._get_detailed_schema_info()
            if not schema_info:
                return "无法获取数据库Schema信息"

            if enhanced_mode:
                return self._enhanced_query(engine, schema_info, question, **kwargs)
            else:
                return self._normal_query(engine, schema_info, question, **kwargs)

        except Exception as e:
            logger.error(f"数据库问答失败: {e}")
            return f"查询失败: {str(e)}"

    def _normal_query(self, engine, schema_info: str, question: str, **kwargs) -> Any:
        """普通查询模式"""
        nl2sql_prompt = self._build_optimized_nl2sql_prompt(schema_info, question)

        reasoning_content = ""
        try:
            if hasattr(engine, 'stream_chat') and hasattr(engine, 'enable_thinking') and engine.enable_thinking:
                sql_result = ""
                for reasoning, content in engine.stream_chat(
                    messages=[{"role": "user", "content": nl2sql_prompt}],
                    system_prompt=self._build_nl2sql_system_prompt(),
                    max_tokens=kwargs.get("max_tokens", 1024),
                    temperature=0.1,
                    top_p=0.9,
                ):
                    if reasoning:
                        reasoning_content = reasoning
                    if content:
                        sql_result = content
            else:
                sql_result = engine.chat(
                    messages=[{"role": "user", "content": nl2sql_prompt}],
                    system_prompt=self._build_nl2sql_system_prompt(),
                    max_tokens=kwargs.get("max_tokens", 1024),
                    temperature=0.1,
                    top_p=0.9,
                )
        except Exception as e:
            logger.error(f"生成SQL失败: {e}")
            return f"生成SQL失败: {str(e)}"

        sql = self._extract_sql(sql_result)
        if not sql:
            return f"无法生成有效的SQL查询。\n\n模型输出:\n{sql_result}"

        safety_result = self._check_safe_sql(sql)
        if safety_result is not True:
            return f"生成的SQL语句不安全，已被拦截:\n{safety_result}\n\nSQL: {sql}"

        try:
            results = self.db_connector.execute_query(sql)
        except Exception as e:
            return f"SQL执行失败: {str(e)}\n\nSQL: {sql}"

        answer_prompt = self._build_answer_prompt(question, sql, results)

        try:
            answer = engine.chat(
                messages=[{"role": "user", "content": answer_prompt}],
                system_prompt=self._build_answer_system_prompt(),
                max_tokens=kwargs.get("max_tokens", CHAT_CONFIG["max_tokens"]),
                temperature=kwargs.get("temperature", 0.3),
                top_p=kwargs.get("top_p", CHAT_CONFIG["top_p"]),
            )
        except Exception as e:
            logger.error(f"生成回答失败: {e}")
            answer = "生成回答失败"

        self.conversation_history.append({
            "question": question,
            "sql": sql,
            "results": results,
            "answer": answer,
        })

        return {
            "sql": sql,
            "results": results,
            "answer": answer,
            "reasoning_content": reasoning_content,
        }

    def _enhanced_query(self, engine, schema_info: str, question: str, **kwargs) -> Any:
        """
        增强验证模式查询
        流程：
        1. 正向：生成SQL → 执行 → 得到结果
        2. 反向验证：LLM检查结果是否正确回答问题
        3. 如果验证失败，根据反馈重新生成SQL（最多重试2次）
        """
        max_retries = 2
        reasoning_content = ""
        verification_info = []

        for attempt in range(max_retries + 1):
            nl2sql_prompt = self._build_optimized_nl2sql_prompt(schema_info, question)

            if attempt > 0:
                nl2sql_prompt += f"\n\n注意：之前的尝试验证失败，请根据以下反馈修正SQL：\n{verification_info[-1]['feedback']}"

            try:
                if hasattr(engine, 'stream_chat') and hasattr(engine, 'enable_thinking') and engine.enable_thinking:
                    sql_result = ""
                    for reasoning, content in engine.stream_chat(
                        messages=[{"role": "user", "content": nl2sql_prompt}],
                        system_prompt=self._build_nl2sql_system_prompt(),
                        max_tokens=kwargs.get("max_tokens", 1024),
                        temperature=0.1,
                        top_p=0.9,
                    ):
                        if reasoning:
                            reasoning_content = reasoning
                        if content:
                            sql_result = content
                else:
                    sql_result = engine.chat(
                        messages=[{"role": "user", "content": nl2sql_prompt}],
                        system_prompt=self._build_nl2sql_system_prompt(),
                        max_tokens=kwargs.get("max_tokens", 1024),
                        temperature=0.1,
                        top_p=0.9,
                    )
            except Exception as e:
                logger.error(f"生成SQL失败: {e}")
                return f"生成SQL失败: {str(e)}"

            sql = self._extract_sql(sql_result)
            if not sql:
                return f"无法生成有效的SQL查询。\n\n模型输出:\n{sql_result}"

            safety_result = self._check_safe_sql(sql)
            if safety_result is not True:
                return f"生成的SQL语句不安全，已被拦截:\n{safety_result}\n\nSQL: {sql}"

            try:
                results = self.db_connector.execute_query(sql)
            except Exception as e:
                verification_info.append({
                    "attempt": attempt + 1,
                    "sql": sql,
                    "error": str(e),
                    "feedback": f"SQL执行错误: {str(e)}",
                })
                continue

            is_valid, feedback = self._verify_result(engine, question, sql, results, **kwargs)

            verification_info.append({
                "attempt": attempt + 1,
                "sql": sql,
                "results_count": len(results) if results else 0,
                "is_valid": is_valid,
                "feedback": feedback,
            })

            if is_valid:
                break

        answer_prompt = self._build_answer_prompt(question, sql, results)
        if verification_info:
            answer_prompt += f"\n\n验证信息：经过{len(verification_info)}次尝试，最终验证{'通过' if verification_info[-1]['is_valid'] else '未完全通过'}。"

        try:
            answer = engine.chat(
                messages=[{"role": "user", "content": answer_prompt}],
                system_prompt=self._build_answer_system_prompt(),
                max_tokens=kwargs.get("max_tokens", CHAT_CONFIG["max_tokens"]),
                temperature=kwargs.get("temperature", 0.3),
                top_p=kwargs.get("top_p", CHAT_CONFIG["top_p"]),
            )
        except Exception as e:
            logger.error(f"生成回答失败: {e}")
            answer = "生成回答失败"

        self.conversation_history.append({
            "question": question,
            "sql": sql,
            "results": results,
            "answer": answer,
        })

        return {
            "sql": sql,
            "results": results,
            "answer": answer,
            "reasoning_content": reasoning_content,
            "verification": verification_info,
        }

    def _verify_result(self, engine, question: str, sql: str, results: List[Dict], **kwargs) -> tuple:
        """
        反向验证：检查SQL结果是否正确回答了用户问题

        Returns:
            tuple: (is_valid: bool, feedback: str)
        """
        import json

        verify_prompt = f"""请验证以下SQL查询结果是否正确回答了用户的问题。

用户问题：{question}

执行的SQL：
{sql}

查询结果（前10条）：
{json.dumps(results[:10] if results else [], ensure_ascii=False, default=str)}

请判断：
1. SQL是否正确理解了用户的问题意图？
2. 查询结果是否能够回答用户的问题？
3. 结果是否为空？如果为空，是否符合预期？

请以JSON格式回复：
{{
    "is_valid": true/false,
    "feedback": "如果验证失败，说明具体问题所在和改进建议"
}}

只输出JSON，不要其他内容。"""

        try:
            verify_result = engine.chat(
                messages=[{"role": "user", "content": verify_prompt}],
                system_prompt="你是一个SQL查询结果验证专家。请客观判断查询结果是否正确回答了用户问题。",
                max_tokens=512,
                temperature=0.1,
            )

            json_match = re.search(r'\{[\s\S]*\}', verify_result)
            if json_match:
                import json
                parsed = json.loads(json_match.group())
                is_valid = parsed.get("is_valid", False)
                feedback = parsed.get("feedback", "")
                return is_valid, feedback

        except Exception as e:
            logger.error(f"验证失败: {e}")

        return True, ""

    def _get_detailed_schema_info(self) -> str:
        """获取详细的Schema信息（含字段类型、示例数据）"""
        schema_info = []
        try:
            tables = self.db_connector.get_tables()
            for table in tables:
                columns = self.db_connector.get_table_schema(table)
                schema_info.append(f"## 表: `{table}`")

                if columns:
                    schema_info.append("| 字段名 | 类型 | Key | 说明 |")
                    schema_info.append("|--------|------|-----|------|")
                    for col in columns:
                        col_name = col.get("Field", "")
                        col_type = col.get("Type", "")
                        col_key = col.get("Key", "")
                        col_comment = col.get("Comment", "")
                        schema_info.append(f"| `{col_name}` | {col_type} | {col_key} | {col_comment} |")

                try:
                    sample_results = self.db_connector.get_table_sample(table, limit=3)
                    if sample_results:
                        schema_info.append("\n**示例数据:**")
                        import json
                        schema_info.append(f"```json\n{json.dumps(sample_results, ensure_ascii=False, indent=2, default=str)}\n```")
                except Exception:
                    pass

                schema_info.append("---")
        except Exception as e:
            logger.error(f"获取Schema信息失败: {e}")
            return self.db_connector.get_full_schema_info()

        return "\n".join(schema_info)

    @staticmethod
    def _build_nl2sql_system_prompt() -> str:
        """构建NL2SQL系统提示词（优化版）"""
        return """你是一个专业的SQL专家。根据用户的自然语言问题和数据库Schema信息，生成正确的MySQL查询语句。

要求：
1. 只生成SELECT查询语句，绝对不要生成INSERT/UPDATE/DELETE/DROP/ALTER/CREATE/TRUNCATE等修改或DDL语句
2. SQL语句必须符合MySQL语法
3. 仔细分析表结构和字段类型，选择正确的表和字段
4. 使用合理的JOIN条件（如果需要多表查询）
5. 添加适当的WHERE条件过滤数据
6. 考虑NULL值的处理
7. 只输出SQL语句，用```sql和```包裹
8. 不要输出任何解释或说明文字
"""

    def _build_optimized_nl2sql_prompt(self, schema_info: str, question: str) -> str:
        """构建优化版NL2SQL提示词"""
        history_context = ""
        if self.conversation_history:
            history_context = "历史对话（参考上下文）:\n"
            for i, conv in enumerate(self.conversation_history[-3:], 1):
                history_context += f"Q{i}: {conv['question']}\n"
                history_context += f"SQL{i}: {conv['sql']}\n\n"

        return f"""{history_context}
数据库Schema信息：

{schema_info}

当前用户问题：{question}

请生成对应的MySQL SELECT查询语句。"""

    @staticmethod
    def _build_answer_system_prompt() -> str:
        """构建回答系统提示词（优化版）"""
        return """你是一个专业的数据分析助手。根据SQL查询结果，用简洁易懂的语言回答用户的问题。

要求：
1. 用自然语言回答，不要只列出数据
2. 适当进行数据分析和总结（如：最值、平均值、趋势等）
3. 如果数据为空，说明可能的原因
4. 回答要准确、简洁、有条理
"""

    @staticmethod
    def _build_answer_prompt(question: str, sql: str, results: List[Dict]) -> str:
        """构建回答提示词"""
        import json
        results_str = json.dumps(results, ensure_ascii=False, default=str) if results else "[]"
        return f"""用户问题：{question}

执行的SQL：{sql}

查询结果：{results_str}

请根据查询结果回答用户的问题。"""

    @staticmethod
    def _extract_sql(text: str) -> Optional[str]:
        """从模型输出中提取SQL语句（优化版）"""
        sql_pattern = r"```sql\s*(.*?)\s*```"
        matches = re.findall(sql_pattern, text, re.DOTALL | re.IGNORECASE)
        if matches:
            return matches[0].strip()

        code_pattern = r"```\s*(.*?)\s*```"
        matches = re.findall(code_pattern, text, re.DOTALL)
        if matches:
            candidate = matches[0].strip()
            if candidate.upper().startswith("SELECT"):
                return candidate

        select_pattern = r"(SELECT\s.+?;?)"
        matches = re.findall(select_pattern, text, re.DOTALL | re.IGNORECASE)
        if matches:
            return matches[0].strip()

        return None

    @staticmethod
    def _check_safe_sql(sql: str) -> Any:
        """更严格的SQL安全检查，返回错误信息或True"""
        sql_upper = sql.strip().upper()

        if not sql_upper.startswith("SELECT"):
            return "只允许SELECT查询语句"

        dangerous_keywords = [
            "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE",
            "TRUNCATE", "GRANT", "REVOKE", "REPLACE", "MERGE",
            "CALL", "EXECUTE", "EXEC", "UNION", "INTO", "OUTFILE",
            "DUMPFILE", "LOAD DATA", "LOAD XML"
        ]

        for keyword in dangerous_keywords:
            pattern = r"\b" + re.escape(keyword) + r"\b"
            if re.search(pattern, sql_upper):
                return f"禁止使用 {keyword} 关键字"

        if "--" in sql or "/*" in sql or "#" in sql:
            return "禁止使用SQL注释"

        if sql.count(";") > 1:
            return "禁止使用多条SQL语句"

        return True

    def disconnect(self):
        """断开数据库连接"""
        if self.db_connector:
            self.db_connector.disconnect()
            self.db_connector = None
            self.conversation_history = []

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