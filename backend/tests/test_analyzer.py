from backend.app.analyzer import analyze_ticket


def test_complete_refund_is_high_confidence_and_automatable():
    result = analyze_ticket(
        {
            "title": "重复扣款退款",
            "description": "订单号 ORD-888888，重复扣款，金额：199.00 元，商品未发货，退款原因是重复支付，请原路退回。",
        }
    )
    assert result["category"] == "退款售后"
    assert result["provider"] == "rules"
    assert result["model"] == "local-rules-v1"
    assert result["priority"] == "P1"
    assert result["confidence"] >= 0.8
    assert result["can_auto_handle"] is True
    assert result["missing_information"] == []
    assert len(result["verification"]) == 3


def test_ambiguous_complaint_requires_human_review():
    result = analyze_ticket(
        {
            "title": "包裹破损投诉",
            "description": "快递包裹破损，之前客服没有解决，我要投诉，照片和订单号之后补充。",
        }
    )
    assert result["can_auto_handle"] is False
    assert result["confidence"] < 0.7
    assert result["risk_flags"]
    assert result["missing_information"]
