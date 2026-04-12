"""
常量定义模块
集中管理应用级别的常量，包括错误码、严重级别、业务常量等
"""

from enum import Enum


class ErrorCode:
    """错误码常量，格式: ERR-模块-序号"""

    DB_CONNECTION = "ERR-DB-001"
    DB_QUERY = "ERR-DB-002"
    DB_TIMEOUT = "ERR-DB-003"
    DB_SCHEMA = "ERR-DB-004"

    LLM_NOT_LOADED = "ERR-LLM-001"
    LLM_CALL = "ERR-LLM-002"
    LLM_TIMEOUT = "ERR-LLM-003"
    LLM_PARSE = "ERR-LLM-004"

    SQL_EXTRACTION = "ERR-SQL-001"
    SQL_SAFETY = "ERR-SQL-002"
    SQL_EXECUTION = "ERR-SQL-003"

    VERIFICATION = "ERR-VRF-001"
    VALIDATION = "ERR-VAL-001"


class ErrorSeverity:
    """错误严重级别"""

    CRITICAL = "critical"
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class QueryPhase:
    """查询阶段常量"""

    THINKING = "thinking"
    PROBE = "probe"
    VERIFICATION = "verification"
    SQL = "sql"
    RESULTS = "results"
    ANSWER = "answer"
    ERROR = "error"
    DONE = "done"


class CacheTTL:
    """缓存过期时间（秒）"""

    SCHEMA = 300
    TABLE_STATS = 300
    PROBE_DATA = 600
    TABLE_LIST = 300


class Database:
    """数据库相关常量"""

    MAX_RECONNECT_ATTEMPTS = 3
    RECONNECT_DELAY = 1
    QUERY_TIMEOUT = 60
    SLOW_QUERY_THRESHOLD = 5
    MAX_SAMPLE_ROWS = 5


class LLM:
    """LLM相关常量"""

    DEFAULT_MAX_TOKENS = 4096
    DEFAULT_TEMPERATURE = 0.1
    DEFAULT_TOP_P = 0.9
    STREAM_TIMEOUT = 120
    CHAT_TIMEOUT = 60


class Generation:
    """生成相关常量"""

    TIMEOUT = 180
    MAX_RETRIES = 2
    MAX_PROBE_TABLES = 5
    MIN_RELEVANCE_SCORE = 0.3
    MAX_HISTORY = 10
    CONTEXT_WINDOW = 4096
    RENDER_UPDATE_INTERVAL = 0.1
    RENDER_MIN_DELTA = 8


class SemanticMapping:
    """
    中英文语义映射词典

    用于将中文查询关键词映射到英文数据库命名惯例，
    解决中文问题无法匹配英文表名/列名的核心问题。

    映射策略：
    - 中文关键词 → 英文同义词列表
    - 每个中文词可映射到多个英文词（如"用户"→["user","account","member"]）
    - 英文词覆盖常见的数据库命名惯例
    """

    CN_TO_EN = {
        "用户": ["user", "account", "member", "usr", "people", "person"],
        "账号": ["account", "user", "login", "credential"],
        "人员": ["person", "people", "staff", "employee", "user", "member"],
        "员工": ["employee", "staff", "worker", "user"],
        "订单": ["order", "purchase", "trade", "transaction"],
        "商品": ["product", "goods", "item", "merchandise", "commodity"],
        "产品": ["product", "item", "goods"],
        "分类": ["category", "class", "type", "group", "sort"],
        "类别": ["category", "class", "type", "group"],
        "部门": ["department", "dept", "division", "org", "organization"],
        "组织": ["organization", "org", "department", "dept", "group"],
        "角色": ["role", "permission", "auth", "authority"],
        "权限": ["permission", "auth", "role", "access", "privilege"],
        "流程": ["process", "flow", "workflow", "proc", "instance"],
        "任务": ["task", "job", "work", "assignment", "todo"],
        "日志": ["log", "record", "history", "audit", "trace", "event"],
        "记录": ["record", "log", "entry", "history", "data"],
        "配置": ["config", "configuration", "setting", "preference", "param"],
        "设置": ["setting", "config", "configuration", "preference"],
        "消息": ["message", "msg", "notification", "notice", "chat"],
        "通知": ["notification", "notice", "message", "alert", "msg"],
        "文件": ["file", "document", "doc", "attachment", "upload"],
        "附件": ["attachment", "file", "upload", "document"],
        "图片": ["image", "img", "photo", "picture", "avatar", "icon"],
        "地址": ["address", "addr", "location", "place"],
        "地区": ["region", "area", "zone", "district", "location", "place"],
        "城市": ["city", "region", "area", "location"],
        "时间": ["time", "date", "datetime", "timestamp", "create_time", "update_time"],
        "日期": ["date", "time", "datetime", "day", "calendar"],
        "金额": ["amount", "money", "price", "cost", "fee", "pay", "salary"],
        "价格": ["price", "cost", "fee", "amount", "rate"],
        "数量": ["count", "quantity", "qty", "num", "total", "sum"],
        "状态": ["status", "state", "flag", "type"],
        "类型": ["type", "category", "kind", "class", "status"],
        "名称": ["name", "title", "label", "alias"],
        "姓名": ["name", "realname", "nickname", "username"],
        "电话": ["phone", "mobile", "tel", "telephone", "cell"],
        "邮箱": ["email", "mail", "mailbox"],
        "密码": ["password", "pwd", "secret", "credential", "token"],
        "系统": ["system", "sys", "app", "application", "platform"],
        "菜单": ["menu", "navigation", "nav", "route", "page"],
        "操作": ["operation", "action", "event", "log", "audit"],
        "审批": ["approval", "approve", "review", "audit"],
        "评论": ["comment", "review", "feedback", "remark"],
        "收藏": ["favorite", "bookmark", "collect", "like", "star"],
        "登录": ["login", "signin", "auth", "session", "token"],
        "注册": ["register", "signup", "enroll", "subscribe"],
        "项目": ["project", "program", "item", "task"],
        "合同": ["contract", "agreement", "deal"],
        "客户": ["customer", "client", "guest", "buyer", "user"],
        "供应商": ["supplier", "vendor", "provider", "seller"],
        "库存": ["inventory", "stock", "warehouse", "storage"],
        "仓库": ["warehouse", "storage", "depot", "inventory"],
        "工资": ["salary", "wage", "pay", "compensation", "income"],
        "考勤": ["attendance", "checkin", "clock", "punch"],
        "请假": ["leave", "absence", "vacation", "timeoff"],
        "报表": ["report", "statistic", "stat", "summary", "dashboard"],
        "统计": ["statistic", "stat", "count", "summary", "total", "report"],
        "分析": ["analysis", "analytics", "statistic", "report"],
        "接口": ["api", "interface", "endpoint", "service"],
        "服务": ["service", "server", "api", "module"],
        "字典": ["dict", "dictionary", "lookup", "enum", "code"],
        "编码": ["code", "id", "no", "number", "key", "sn"],
        "编号": ["id", "no", "number", "code", "sn", "seq"],
        "版本": ["version", "ver", "rev", "release"],
    }

    LOW_PRIORITY_PREFIXES = [
        "act_hi_",
        "act_re_",
        "act_ru_",
        "act_ge_",
        "act_id_",
        "log_",
        "sys_log",
        "audit_",
        "trace_",
        "temp_",
        "tmp_",
        "backup_",
        "bak_",
        "test_",
        "demo_",
        "sample_",
        "migrate_",
        "quartz_",
        "qrtz_",
        "gen_",
    ]

    CORE_TABLE_INDICATORS = [
        "user",
        "account",
        "order",
        "product",
        "customer",
        "employee",
        "department",
        "role",
        "permission",
        "menu",
        "config",
        "dict",
        "category",
        "file",
        "message",
        "notification",
        "task",
        "project",
        "contract",
        "supplier",
        "inventory",
        "salary",
        "attendance",
    ]
