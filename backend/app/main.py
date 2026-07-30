import os
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .analyzer import analyze_ticket
from .database import Database
from .deepseek import (
    DEEPSEEK_BASE_URL,
    DEEPSEEK_MODEL,
    DeepSeekAPIError,
    analyze_with_deepseek,
    verify_deepseek_key,
)
from .schemas import AnalysisConfirm, AnalysisEdit, AnalysisRun, TicketCreate, TicketStatusUpdate


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def create_app(db_path: Optional[str] = None, seed_data: bool = True) -> FastAPI:
    resolved_db_path = db_path or os.getenv(
        "TICKET_DB_PATH", str(PROJECT_ROOT / "data" / "tickets.db")
    )
    database = Database(resolved_db_path)
    database.initialize()
    seeded_ids = database.seed() if seed_data else []
    if seeded_ids:
        for ticket_id in seeded_ids[:2]:
            ticket = database.get_ticket(ticket_id)
            if ticket:
                database.save_analysis(ticket_id, analyze_ticket(ticket), actor="演示数据初始化")

    app = FastAPI(
        title="AI 工单处理工作台 API",
        description="DeepSeek 语义分析、规则补充验证与人工复核 API",
        version="1.1.0",
    )
    app.state.database = database
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health", tags=["system"])
    def health():
        return {"status": "ok", "service": "ticket-workbench"}

    @app.get("/api/stats", tags=["tickets"])
    def get_stats():
        return database.stats()

    @app.get("/api/ai/config", tags=["analysis"])
    def get_ai_config():
        return {
            "provider": "deepseek",
            "base_url": DEEPSEEK_BASE_URL,
            "model": DEEPSEEK_MODEL,
            "key_persistence": "memory_only",
            "fallback_mode": "rules",
        }

    @app.post("/api/ai/verify", tags=["analysis"])
    async def verify_ai_connection(
        api_key: Optional[str] = Header(default=None, alias="X-DeepSeek-API-Key"),
    ):
        if not api_key or len(api_key.strip()) < 16:
            raise HTTPException(status_code=400, detail="请输入有效的 DeepSeek API 密钥")
        try:
            return await verify_deepseek_key(api_key.strip())
        except DeepSeekAPIError as error:
            raise HTTPException(status_code=error.status_code, detail=error.message) from error

    @app.get("/api/tickets", tags=["tickets"])
    def list_tickets(
        search: str = "",
        priority: str = "",
        status_filter: str = Query(default="", alias="status"),
        category: str = "",
        analysis_status: str = "",
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=20, ge=1, le=100),
    ):
        return database.list_tickets(
            search=search.strip(),
            priority=priority,
            status=status_filter,
            category=category,
            analysis_status=analysis_status,
            page=page,
            page_size=page_size,
        )

    @app.post("/api/tickets", status_code=status.HTTP_201_CREATED, tags=["tickets"])
    def create_ticket(payload: TicketCreate):
        return database.create_ticket(payload.model_dump())

    @app.get("/api/tickets/{ticket_id}", tags=["tickets"])
    def get_ticket(ticket_id: int):
        ticket = database.get_ticket(ticket_id)
        if ticket is None:
            raise HTTPException(status_code=404, detail="工单不存在")
        return ticket

    @app.post("/api/tickets/{ticket_id}/analyze", tags=["analysis"])
    async def run_analysis(
        ticket_id: int,
        payload: AnalysisRun = AnalysisRun(),
        api_key: Optional[str] = Header(default=None, alias="X-DeepSeek-API-Key"),
    ):
        ticket = database.get_ticket(ticket_id)
        if ticket is None:
            raise HTTPException(status_code=404, detail="工单不存在")
        if payload.mode == "rules":
            result = analyze_ticket(ticket)
            return database.save_analysis(ticket_id, result, actor="本地规则分析器")
        if not api_key or len(api_key.strip()) < 16:
            raise HTTPException(status_code=400, detail="请先配置 DeepSeek API 密钥")
        try:
            result = await analyze_with_deepseek(ticket, api_key.strip())
        except DeepSeekAPIError as error:
            raise HTTPException(status_code=error.status_code, detail=error.message) from error
        return database.save_analysis(ticket_id, result, actor="DeepSeek v4 Flash")

    @app.patch("/api/tickets/{ticket_id}/analysis", tags=["analysis"])
    def edit_analysis(ticket_id: int, payload: AnalysisEdit):
        changes = payload.model_dump(exclude_none=True)
        analysis = database.update_analysis(ticket_id, changes)
        if analysis is None:
            raise HTTPException(status_code=404, detail="请先触发 AI 分析")
        return analysis

    @app.post("/api/tickets/{ticket_id}/analysis/confirm", tags=["analysis"])
    def confirm_analysis(ticket_id: int, payload: AnalysisConfirm):
        ticket = database.confirm_analysis(ticket_id, payload.review_note)
        if ticket is None:
            raise HTTPException(status_code=404, detail="请先触发 AI 分析")
        return ticket

    @app.patch("/api/tickets/{ticket_id}/status", tags=["tickets"])
    def update_ticket_status(ticket_id: int, payload: TicketStatusUpdate):
        ticket = database.update_status(ticket_id, payload.status, payload.note)
        if ticket is None:
            raise HTTPException(status_code=404, detail="工单不存在")
        return ticket

    frontend_dist = PROJECT_ROOT / "frontend" / "dist"
    if frontend_dist.exists():
        app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")

    return app


app = create_app()
