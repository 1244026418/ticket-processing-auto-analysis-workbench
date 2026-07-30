import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _loads(value: Optional[str], default: Any) -> Any:
    if not value:
        return default
    return json.loads(value)


class Database:
    def __init__(self, path: str):
        self.path = str(Path(path).resolve())

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS tickets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_no TEXT UNIQUE,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    requester_name TEXT NOT NULL,
                    contact TEXT NOT NULL DEFAULT '',
                    channel TEXT NOT NULL DEFAULT 'web',
                    category TEXT NOT NULL DEFAULT '待分类',
                    priority TEXT NOT NULL DEFAULT 'P2',
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS analyses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_id INTEGER NOT NULL UNIQUE,
                    provider TEXT NOT NULL DEFAULT 'rules',
                    model TEXT NOT NULL DEFAULT 'local-rules-v1',
                    category TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    evidence_json TEXT NOT NULL,
                    suggested_role TEXT NOT NULL,
                    suggested_team TEXT NOT NULL,
                    can_auto_handle INTEGER NOT NULL DEFAULT 0,
                    action_type TEXT NOT NULL,
                    action_suggestion TEXT NOT NULL,
                    missing_information_json TEXT NOT NULL,
                    verification_json TEXT NOT NULL,
                    risk_flags_json TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'generated',
                    version INTEGER NOT NULL DEFAULT 1,
                    review_note TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    confirmed_at TEXT,
                    FOREIGN KEY(ticket_id) REFERENCES tickets(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS ticket_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_id INTEGER NOT NULL,
                    event_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    detail TEXT NOT NULL DEFAULT '',
                    actor TEXT NOT NULL DEFAULT '系统',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(ticket_id) REFERENCES tickets(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_tickets_status ON tickets(status);
                CREATE INDEX IF NOT EXISTS idx_tickets_priority ON tickets(priority);
                CREATE INDEX IF NOT EXISTS idx_events_ticket_id ON ticket_events(ticket_id);
                """
            )
            analysis_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(analyses)").fetchall()
            }
            if "provider" not in analysis_columns:
                connection.execute(
                    "ALTER TABLE analyses ADD COLUMN provider TEXT NOT NULL DEFAULT 'rules'"
                )
            if "model" not in analysis_columns:
                connection.execute(
                    "ALTER TABLE analyses ADD COLUMN model TEXT NOT NULL DEFAULT 'local-rules-v1'"
                )

    def count_tickets(self) -> int:
        with self.connect() as connection:
            row = connection.execute("SELECT COUNT(*) AS count FROM tickets").fetchone()
        return int(row["count"])

    def create_ticket(self, payload: Dict[str, Any], created_at: Optional[str] = None) -> Dict[str, Any]:
        timestamp = created_at or utc_now()
        with self.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO tickets (
                    ticket_no, title, description, requester_name, contact, channel,
                    category, priority, status, created_at, updated_at
                ) VALUES (NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload["title"],
                    payload["description"],
                    payload.get("requester_name", "匿名用户"),
                    payload.get("contact", ""),
                    payload.get("channel", "web"),
                    payload.get("category", "待分类"),
                    payload.get("priority", "P2"),
                    payload.get("status", "pending"),
                    timestamp,
                    timestamp,
                ),
            )
            ticket_id = int(cursor.lastrowid)
            ticket_no = "TK-{0}-{1:04d}".format(datetime.now().year, ticket_id)
            connection.execute(
                "UPDATE tickets SET ticket_no = ? WHERE id = ?", (ticket_no, ticket_id)
            )
            self._add_event(
                connection,
                ticket_id,
                "created",
                "工单已创建",
                "来源：{0}".format(payload.get("channel", "web")),
                "系统",
                timestamp,
            )
        ticket = self.get_ticket(ticket_id)
        if ticket is None:
            raise RuntimeError("创建工单失败")
        return ticket

    def list_tickets(
        self,
        search: str = "",
        priority: str = "",
        status: str = "",
        category: str = "",
        analysis_status: str = "",
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, Any]:
        clauses: List[str] = []
        params: List[Any] = []
        if search:
            clauses.append("(t.title LIKE ? OR t.ticket_no LIKE ? OR t.description LIKE ?)")
            query = "%{0}%".format(search)
            params.extend([query, query, query])
        if priority:
            clauses.append("t.priority = ?")
            params.append(priority)
        if status:
            clauses.append("t.status = ?")
            params.append(status)
        if category:
            clauses.append("t.category = ?")
            params.append(category)
        if analysis_status == "unanalyzed":
            clauses.append("a.id IS NULL")
        elif analysis_status:
            clauses.append("a.status = ?")
            params.append(analysis_status)

        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        base = " FROM tickets t LEFT JOIN analyses a ON a.ticket_id = t.id" + where
        offset = (page - 1) * page_size
        with self.connect() as connection:
            total_row = connection.execute("SELECT COUNT(*) AS count" + base, params).fetchone()
            rows = connection.execute(
                """
                SELECT t.*, a.status AS analysis_status, a.confidence AS analysis_confidence,
                       a.provider AS analysis_provider, a.model AS analysis_model,
                       a.can_auto_handle AS analysis_can_auto_handle,
                       a.missing_information_json AS analysis_missing_information_json
                """
                + base
                + " ORDER BY t.created_at DESC, t.id DESC LIMIT ? OFFSET ?",
                params + [page_size, offset],
            ).fetchall()
        return {
            "items": [self._ticket_row(row, compact=True) for row in rows],
            "total": int(total_row["count"]),
            "page": page,
            "page_size": page_size,
        }

    def get_ticket(self, ticket_id: int) -> Optional[Dict[str, Any]]:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM tickets WHERE id = ?", (ticket_id,)
            ).fetchone()
            if row is None:
                return None
            analysis_row = connection.execute(
                "SELECT * FROM analyses WHERE ticket_id = ?", (ticket_id,)
            ).fetchone()
            event_rows = connection.execute(
                "SELECT * FROM ticket_events WHERE ticket_id = ? ORDER BY created_at DESC, id DESC",
                (ticket_id,),
            ).fetchall()
        ticket = self._ticket_row(row)
        ticket["analysis"] = self._analysis_row(analysis_row) if analysis_row else None
        ticket["events"] = [dict(event) for event in event_rows]
        return ticket

    def get_analysis(self, ticket_id: int) -> Optional[Dict[str, Any]]:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM analyses WHERE ticket_id = ?", (ticket_id,)
            ).fetchone()
        return self._analysis_row(row) if row else None

    def save_analysis(self, ticket_id: int, result: Dict[str, Any], actor: str = "AI 分析器") -> Dict[str, Any]:
        timestamp = utc_now()
        with self.connect() as connection:
            existing = connection.execute(
                "SELECT id, version FROM analyses WHERE ticket_id = ?", (ticket_id,)
            ).fetchone()
            values: Tuple[Any, ...] = (
                result.get("provider", "rules"),
                result.get("model", "local-rules-v1"),
                result["category"],
                result["priority"],
                result["summary"],
                result["confidence"],
                json.dumps(result["evidence"], ensure_ascii=False),
                result["suggested_role"],
                result["suggested_team"],
                int(result["can_auto_handle"]),
                result["action_type"],
                result["action_suggestion"],
                json.dumps(result["missing_information"], ensure_ascii=False),
                json.dumps(result["verification"], ensure_ascii=False),
                json.dumps(result["risk_flags"], ensure_ascii=False),
            )
            if existing:
                version = int(existing["version"]) + 1
                connection.execute(
                    """
                    UPDATE analyses SET
                        provider = ?, model = ?, category = ?, priority = ?, summary = ?, confidence = ?, evidence_json = ?,
                        suggested_role = ?, suggested_team = ?, can_auto_handle = ?, action_type = ?,
                        action_suggestion = ?, missing_information_json = ?, verification_json = ?,
                        risk_flags_json = ?, status = 'generated', version = ?, review_note = '',
                        updated_at = ?, confirmed_at = NULL
                    WHERE ticket_id = ?
                    """,
                    values + (version, timestamp, ticket_id),
                )
            else:
                version = 1
                connection.execute(
                    """
                    INSERT INTO analyses (
                        ticket_id, provider, model, category, priority, summary, confidence, evidence_json,
                        suggested_role, suggested_team, can_auto_handle, action_type,
                        action_suggestion, missing_information_json, verification_json,
                        risk_flags_json, status, version, review_note, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'generated', ?, '', ?, ?)
                    """,
                    (ticket_id,) + values + (version, timestamp, timestamp),
                )
            connection.execute(
                "UPDATE tickets SET updated_at = ? WHERE id = ?", (timestamp, ticket_id)
            )
            self._add_event(
                connection,
                ticket_id,
                "analysis_generated",
                "AI 分析已完成",
                "版本 v{0}，模型 {1}，置信度 {2}%".format(
                    version,
                    result.get("model", "local-rules-v1"),
                    round(result["confidence"] * 100),
                ),
                actor,
                timestamp,
            )
        analysis = self.get_analysis(ticket_id)
        if analysis is None:
            raise RuntimeError("保存分析失败")
        return analysis

    def update_analysis(self, ticket_id: int, changes: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        existing = self.get_analysis(ticket_id)
        if existing is None:
            return None
        allowed = {
            "category": "category",
            "priority": "priority",
            "summary": "summary",
            "suggested_role": "suggested_role",
            "suggested_team": "suggested_team",
            "can_auto_handle": "can_auto_handle",
            "action_suggestion": "action_suggestion",
            "missing_information": "missing_information_json",
        }
        assignments: List[str] = []
        params: List[Any] = []
        changed_labels: List[str] = []
        for key, column in allowed.items():
            if key not in changes or changes[key] is None:
                continue
            value = changes[key]
            if key == "can_auto_handle":
                value = int(value)
            elif key == "missing_information":
                value = json.dumps(value, ensure_ascii=False)
            assignments.append(column + " = ?")
            params.append(value)
            changed_labels.append(key)
        timestamp = utc_now()
        assignments.extend(
            ["status = 'modified'", "version = version + 1", "review_note = ?", "updated_at = ?", "confirmed_at = NULL"]
        )
        params.extend([changes.get("review_note", ""), timestamp, ticket_id])
        with self.connect() as connection:
            connection.execute(
                "UPDATE analyses SET " + ", ".join(assignments) + " WHERE ticket_id = ?",
                params,
            )
            connection.execute(
                "UPDATE tickets SET updated_at = ? WHERE id = ?", (timestamp, ticket_id)
            )
            detail = "修改字段：" + "、".join(changed_labels)
            if changes.get("review_note"):
                detail += "；备注：" + changes["review_note"]
            self._add_event(
                connection,
                ticket_id,
                "analysis_modified",
                "AI 建议已人工修改",
                detail,
                "客服专员",
                timestamp,
            )
        return self.get_analysis(ticket_id)

    def confirm_analysis(self, ticket_id: int, review_note: str = "") -> Optional[Dict[str, Any]]:
        existing = self.get_analysis(ticket_id)
        if existing is None:
            return None
        timestamp = utc_now()
        with self.connect() as connection:
            connection.execute(
                """
                UPDATE analyses
                SET status = 'confirmed', review_note = ?, confirmed_at = ?, updated_at = ?
                WHERE ticket_id = ?
                """,
                (review_note, timestamp, timestamp, ticket_id),
            )
            connection.execute(
                """
                UPDATE tickets
                SET category = ?, priority = ?,
                    status = CASE WHEN status = 'pending' THEN 'processing' ELSE status END,
                    updated_at = ?
                WHERE id = ?
                """,
                (existing["category"], existing["priority"], timestamp, ticket_id),
            )
            detail = "已应用分类 {0}、优先级 {1}".format(
                existing["category"], existing["priority"]
            )
            if review_note:
                detail += "；备注：" + review_note
            self._add_event(
                connection,
                ticket_id,
                "analysis_confirmed",
                "AI 建议已确认并应用",
                detail,
                "客服专员",
                timestamp,
            )
        return self.get_ticket(ticket_id)

    def update_status(self, ticket_id: int, status: str, note: str = "") -> Optional[Dict[str, Any]]:
        ticket = self.get_ticket(ticket_id)
        if ticket is None:
            return None
        timestamp = utc_now()
        labels = {"pending": "待处理", "processing": "处理中", "closed": "已关闭"}
        with self.connect() as connection:
            connection.execute(
                "UPDATE tickets SET status = ?, updated_at = ? WHERE id = ?",
                (status, timestamp, ticket_id),
            )
            detail = "{0} -> {1}".format(labels.get(ticket["status"], ticket["status"]), labels[status])
            if note:
                detail += "；备注：" + note
            self._add_event(
                connection,
                ticket_id,
                "status_changed",
                "工单状态已更新",
                detail,
                "客服专员",
                timestamp,
            )
        return self.get_ticket(ticket_id)

    def stats(self) -> Dict[str, Any]:
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN t.status = 'pending' THEN 1 ELSE 0 END) AS pending,
                    SUM(CASE WHEN t.priority = 'P0' THEN 1 ELSE 0 END) AS high_priority,
                    SUM(CASE WHEN a.id IS NOT NULL THEN 1 ELSE 0 END) AS analyzed,
                    SUM(CASE WHEN a.status IN ('generated', 'modified') THEN 1 ELSE 0 END) AS awaiting_review,
                    SUM(CASE WHEN a.can_auto_handle = 1 THEN 1 ELSE 0 END) AS automatable
                FROM tickets t
                LEFT JOIN analyses a ON a.ticket_id = t.id
                """
            ).fetchone()
            categories = connection.execute(
                """
                SELECT category, COUNT(*) AS count
                FROM tickets
                GROUP BY category
                ORDER BY count DESC, category ASC
                """
            ).fetchall()
        return {
            "total": int(row["total"] or 0),
            "pending": int(row["pending"] or 0),
            "high_priority": int(row["high_priority"] or 0),
            "analyzed": int(row["analyzed"] or 0),
            "awaiting_review": int(row["awaiting_review"] or 0),
            "automatable": int(row["automatable"] or 0),
            "categories": [dict(item) for item in categories],
        }

    def seed(self) -> List[int]:
        if self.count_tickets() > 0:
            return []
        now = datetime.now(timezone.utc).replace(microsecond=0)
        tickets = [
            {
                "title": "重复扣款后申请原路退款",
                "description": "订单号 ORD-20260728-8812，支付时重复扣款，重复金额：299.00 元。商品尚未发货，请将多扣款项原路退回，退款原因是重复支付。",
                "requester_name": "林女士",
                "contact": "lin***@example.com",
                "channel": "app",
                "category": "退款售后",
                "priority": "P1",
                "status": "pending",
            },
            {
                "title": "包裹破损，客服处理结果有争议",
                "description": "收到的包裹外箱严重破损，里面的商品也有划痕。之前联系过客服但没有解决，我要投诉并要求尽快处理。暂时找不到订单号，照片稍后补充。",
                "requester_name": "周先生",
                "contact": "138****6621",
                "channel": "phone",
                "category": "物流投诉",
                "priority": "P1",
                "status": "pending",
            },
            {
                "title": "账号疑似被盗且完全无法登录",
                "description": "今天发现登录密码被修改，绑定手机也收不到验证码，账号里有未使用余额，怀疑存在盗号风险，请紧急冻结账号。错误码 LOGIN-403。",
                "requester_name": "陈先生",
                "contact": "chen***@example.com",
                "channel": "web",
                "category": "账号安全",
                "priority": "P0",
                "status": "processing",
            },
            {
                "title": "电子发票抬头需要更正",
                "description": "订单号 ORD-20260719-2033 的电子发票公司抬头写错了，需要改为上海远帆科技有限公司，税号 91310000MA1K4X9H2Q，发送到 finance@example.com。",
                "requester_name": "王女士",
                "contact": "finance@example.com",
                "channel": "email",
                "category": "发票问题",
                "priority": "P2",
                "status": "pending",
            },
            {
                "title": "物流信息三天没有更新",
                "description": "订单 ORD-20260724-1908 显示已经揽收，但物流轨迹三天没有更新，希望查询包裹当前所在位置和预计送达时间。",
                "requester_name": "赵女士",
                "contact": "zhao***@example.com",
                "channel": "app",
                "category": "物流配送",
                "priority": "P2",
                "status": "processing",
            },
            {
                "title": "修改登录手机号后收不到验证码",
                "description": "昨晚换绑手机号后一直收不到登录验证码，iOS 19.2 客户端，重启和重新安装都试过，没有显示错误码。",
                "requester_name": "何先生",
                "contact": "he***@example.com",
                "channel": "web",
                "category": "登录异常",
                "priority": "P2",
                "status": "pending",
            },
            {
                "title": "咨询会员续费后的权益生效时间",
                "description": "今天完成了年度会员续费，支付已经成功，但权益页面仍显示下月到期，请问续费权益什么时候会更新？",
                "requester_name": "孙女士",
                "contact": "sun***@example.com",
                "channel": "app",
                "category": "其他咨询",
                "priority": "P2",
                "status": "closed",
            },
            {
                "title": "企业采购订单申请批量开票",
                "description": "本月有 12 笔企业采购订单需要合并开具增值税专用发票，请告知需要提供哪些订单和公司资料。",
                "requester_name": "方先生",
                "contact": "fang***@example.com",
                "channel": "email",
                "category": "发票问题",
                "priority": "P2",
                "status": "pending",
            },
        ]
        ids: List[int] = []
        for index, ticket in enumerate(tickets):
            created = (now - timedelta(hours=index * 7 + 1)).isoformat()
            ids.append(self.create_ticket(ticket, created_at=created)["id"])
        return ids

    @staticmethod
    def _add_event(
        connection: sqlite3.Connection,
        ticket_id: int,
        event_type: str,
        title: str,
        detail: str,
        actor: str,
        created_at: Optional[str] = None,
    ) -> None:
        connection.execute(
            """
            INSERT INTO ticket_events (ticket_id, event_type, title, detail, actor, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (ticket_id, event_type, title, detail, actor, created_at or utc_now()),
        )

    @staticmethod
    def _ticket_row(row: sqlite3.Row, compact: bool = False) -> Dict[str, Any]:
        data = {
            "id": int(row["id"]),
            "ticket_no": row["ticket_no"],
            "title": row["title"],
            "description": row["description"],
            "requester_name": row["requester_name"],
            "contact": row["contact"],
            "channel": row["channel"],
            "category": row["category"],
            "priority": row["priority"],
            "status": row["status"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
        if compact and "analysis_status" in row.keys():
            data["analysis_status"] = row["analysis_status"]
            data["analysis_confidence"] = row["analysis_confidence"]
            data["analysis_provider"] = row["analysis_provider"]
            data["analysis_model"] = row["analysis_model"]
            data["analysis_can_auto_handle"] = bool(row["analysis_can_auto_handle"]) if row["analysis_status"] else None
            data["analysis_missing_count"] = len(
                _loads(row["analysis_missing_information_json"], [])
            )
        return data

    @staticmethod
    def _analysis_row(row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": int(row["id"]),
            "ticket_id": int(row["ticket_id"]),
            "provider": row["provider"],
            "model": row["model"],
            "category": row["category"],
            "priority": row["priority"],
            "summary": row["summary"],
            "confidence": float(row["confidence"]),
            "evidence": _loads(row["evidence_json"], []),
            "suggested_role": row["suggested_role"],
            "suggested_team": row["suggested_team"],
            "can_auto_handle": bool(row["can_auto_handle"]),
            "action_type": row["action_type"],
            "action_suggestion": row["action_suggestion"],
            "missing_information": _loads(row["missing_information_json"], []),
            "verification": _loads(row["verification_json"], []),
            "risk_flags": _loads(row["risk_flags_json"], []),
            "status": row["status"],
            "version": int(row["version"]),
            "review_note": row["review_note"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "confirmed_at": row["confirmed_at"],
        }
