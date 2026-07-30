import json

import httpx
import pytest

from backend.app.deepseek import (
    DeepSeekAPIError,
    analyze_with_deepseek,
    verify_deepseek_key,
)


@pytest.fixture
def anyio_backend():
    return "asyncio"


def sample_ticket():
    return {
        "ticket_no": "TK-TEST-0001",
        "title": "重复扣款后申请退款",
        "description": "订单号 ORD-TEST-8801，重复扣款，金额：199.00 元，商品未发货，退款原因是重复支付。",
        "channel": "app",
    }


@pytest.mark.anyio
async def test_deepseek_structured_result_is_validated_and_merged():
    async def handler(request):
        assert request.headers["Authorization"] == "Bearer sk-unit-test-key"
        request_payload = json.loads(request.content)
        assert request_payload["model"] == "deepseek-v4-flash"
        assert request_payload["response_format"] == {"type": "json_object"}
        model_result = {
            "category": "退款售后",
            "priority": "P1",
            "summary": "用户反馈订单发生重复扣款，希望将多扣的 199 元原路退回。",
            "confidence": 0.94,
            "evidence": ["工单明确出现重复扣款和退款诉求", "提供了订单号与退款金额"],
            "suggested_role": "退款审核专员",
            "suggested_team": "交易与售后组",
            "can_auto_handle": True,
            "action_suggestion": "核对支付流水后模拟提交 199 元原路退款，执行前由客服确认。",
            "missing_information": [],
        }
        return httpx.Response(
            200,
            json={
                "model": "deepseek-v4-flash",
                "choices": [{"message": {"content": json.dumps(model_result, ensure_ascii=False)}}],
            },
        )

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        result = await analyze_with_deepseek(sample_ticket(), "sk-unit-test-key", client)

    assert result["provider"] == "deepseek"
    assert result["model"] == "deepseek-v4-flash"
    assert result["category"] == "退款售后"
    assert result["can_auto_handle"] is True
    assert len(result["verification"]) == 4
    assert result["verification"][0]["status"] == "passed"


@pytest.mark.anyio
async def test_invalid_key_returns_public_error_without_upstream_body():
    async def handler(request):
        return httpx.Response(401, json={"error": {"message": "sensitive upstream detail"}})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        with pytest.raises(DeepSeekAPIError) as error:
            await verify_deepseek_key("sk-invalid-test-key", client)

    assert error.value.status_code == 401
    assert error.value.message == "DeepSeek API 密钥无效或已失效"
    assert "sensitive" not in error.value.message

