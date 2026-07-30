from fastapi.testclient import TestClient

from backend.app.main import create_app


def test_complete_ticket_workflow(tmp_path):
    app = create_app(str(tmp_path / "test.db"), seed_data=False)
    with TestClient(app) as client:
        created = client.post(
            "/api/tickets",
            json={
                "title": "重复扣款需要退款",
                "description": "订单号 ORD-TEST-1001，重复扣款，金额：88.00 元，商品未发货，退款原因是重复支付。",
                "requester_name": "测试用户",
                "contact": "test@example.com",
                "channel": "web",
            },
        )
        assert created.status_code == 201
        ticket = created.json()
        ticket_id = ticket["id"]
        assert ticket["ticket_no"].startswith("TK-")

        listed = client.get("/api/tickets", params={"search": "重复扣款"})
        assert listed.status_code == 200
        assert listed.json()["total"] == 1

        analyzed = client.post(
            "/api/tickets/{0}/analyze".format(ticket_id), json={"mode": "rules"}
        )
        assert analyzed.status_code == 200
        analysis = analyzed.json()
        assert analysis["category"] == "退款售后"
        assert analysis["provider"] == "rules"
        assert analysis["can_auto_handle"] is True
        assert analysis["status"] == "generated"

        modified = client.patch(
            "/api/tickets/{0}/analysis".format(ticket_id),
            json={
                "priority": "P2",
                "review_note": "金额较低，人工调整优先级",
            },
        )
        assert modified.status_code == 200
        assert modified.json()["priority"] == "P2"
        assert modified.json()["status"] == "modified"

        confirmed = client.post(
            "/api/tickets/{0}/analysis/confirm".format(ticket_id),
            json={"review_note": "已核对支付记录"},
        )
        assert confirmed.status_code == 200
        confirmed_ticket = confirmed.json()
        assert confirmed_ticket["priority"] == "P2"
        assert confirmed_ticket["status"] == "processing"
        assert confirmed_ticket["analysis"]["status"] == "confirmed"

        closed = client.patch(
            "/api/tickets/{0}/status".format(ticket_id),
            json={"status": "closed", "note": "处理完成"},
        )
        assert closed.status_code == 200
        closed_ticket = closed.json()
        assert closed_ticket["status"] == "closed"
        assert len(closed_ticket["events"]) >= 5

        stats = client.get("/api/stats")
        assert stats.status_code == 200
        assert stats.json()["total"] == 1
        assert stats.json()["analyzed"] == 1


def test_validation_and_missing_resources(tmp_path):
    app = create_app(str(tmp_path / "validation.db"), seed_data=False)
    with TestClient(app) as client:
        invalid = client.post("/api/tickets", json={"title": "短", "description": "少"})
        assert invalid.status_code == 422
        assert client.get("/api/tickets/999").status_code == 404
        assert client.post("/api/tickets/999/analyze").status_code == 404
        assert (
            client.patch(
                "/api/tickets/999/status", json={"status": "closed", "note": ""}
            ).status_code
            == 404
        )


def test_deepseek_mode_requires_api_key(tmp_path):
    app = create_app(str(tmp_path / "key-required.db"), seed_data=False)
    with TestClient(app) as client:
        ticket = client.post(
            "/api/tickets",
            json={
                "title": "登录验证码异常",
                "description": "登录时一直收不到验证码，客户端没有显示错误码。",
                "requester_name": "测试用户",
                "channel": "web",
            },
        ).json()
        response = client.post(
            "/api/tickets/{0}/analyze".format(ticket["id"]),
            json={"mode": "deepseek"},
        )
        assert response.status_code == 400
        assert "DeepSeek API 密钥" in response.json()["detail"]


def test_deepseek_key_is_forwarded_but_not_persisted(tmp_path, monkeypatch):
    from backend.app import main as main_module
    from backend.app.analyzer import analyze_ticket

    received = {}

    async def fake_deepseek(ticket, api_key):
        received["key"] = api_key
        result = analyze_ticket(ticket)
        result.update({"provider": "deepseek", "model": "deepseek-v4-flash"})
        return result

    monkeypatch.setattr(main_module, "analyze_with_deepseek", fake_deepseek)
    db_path = tmp_path / "no-secret.db"
    app = create_app(str(db_path), seed_data=False)
    test_key = "sk-test-only-not-a-real-key"
    with TestClient(app) as client:
        ticket = client.post(
            "/api/tickets",
            json={
                "title": "重复扣款申请退款",
                "description": "订单号 ORD-TEST-9001，重复扣款金额：99.00 元，商品未发货，申请退款。",
                "requester_name": "测试用户",
                "channel": "app",
            },
        ).json()
        response = client.post(
            "/api/tickets/{0}/analyze".format(ticket["id"]),
            json={"mode": "deepseek"},
            headers={"X-DeepSeek-API-Key": test_key},
        )
        assert response.status_code == 200
        assert response.json()["provider"] == "deepseek"
        assert response.json()["model"] == "deepseek-v4-flash"
    assert received["key"] == test_key
    assert test_key.encode("utf-8") not in db_path.read_bytes()

