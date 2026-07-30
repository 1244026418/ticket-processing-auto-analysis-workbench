import re
from typing import Any, Dict, List, Optional, Tuple


CATEGORY_RULES: Dict[str, List[str]] = {
    "退款售后": ["退款", "退钱", "重复扣款", "取消订单", "原路退回", "退货"],
    "登录异常": ["登录", "登陆", "验证码", "密码", "账号", "换绑"],
    "发票问题": ["发票", "开票", "抬头", "税号", "专票"],
    "物流配送": ["物流", "快递", "包裹", "配送", "揽收", "送达", "破损", "丢失"],
    "服务投诉": ["投诉", "态度", "无人处理", "没有解决", "有争议", "不满意"],
}

TEAM_RULES: Dict[str, Tuple[str, str]] = {
    "退款售后": ("退款审核专员", "交易与售后组"),
    "登录异常": ("账号安全专员", "账号与安全组"),
    "发票问题": ("开票专员", "财税支持组"),
    "物流配送": ("物流协调专员", "履约支持组"),
    "服务投诉": ("客诉升级专员", "客户体验组"),
    "其他咨询": ("一线客服", "综合支持组"),
}

RISK_KEYWORDS = ["盗刷", "被盗", "欺诈", "报警", "法律", "人身", "丢失", "破损", "投诉", "争议"]
P0_KEYWORDS = ["数据泄露", "盗刷", "被盗", "大面积", "生产故障", "紧急冻结", "人身"]
P1_KEYWORDS = ["退款", "重复扣款", "投诉", "破损", "丢失", "无法登录", "完全无法"]


def _find_order_no(text: str) -> Optional[str]:
    match = re.search(r"(?:订单(?:号|编号)?|order)\s*[:：#]?\s*([A-Z0-9-]{6,})", text, re.IGNORECASE)
    return match.group(1) if match else None


def _find_amount(text: str) -> Optional[str]:
    match = re.search(r"(?:金额\s*[:：]?\s*|[￥¥])\s*(\d+(?:\.\d{1,2})?)", text)
    return match.group(1) if match else None


def _category_scores(text: str) -> Dict[str, List[str]]:
    return {
        category: [keyword for keyword in keywords if keyword.lower() in text.lower()]
        for category, keywords in CATEGORY_RULES.items()
    }


def _priority(text: str, category: str, amount: Optional[str]) -> Tuple[str, str]:
    p0_hit = next((item for item in P0_KEYWORDS if item in text), None)
    if p0_hit:
        return "P0", "检测到高风险或紧急信号“{0}”".format(p0_hit)
    p1_hit = next((item for item in P1_KEYWORDS if item in text), None)
    if p1_hit:
        return "P1", "检测到需优先响应的信号“{0}”".format(p1_hit)
    if amount and float(amount) >= 1000:
        return "P1", "涉及金额达到 1000 元以上"
    if category in ("退款售后", "服务投诉"):
        return "P1", "该类型按服务规则进入优先队列"
    return "P2", "未发现紧急或高风险信号"


def _missing_information(category: str, text: str, order_no: Optional[str], amount: Optional[str]) -> List[str]:
    missing: List[str] = []
    if category == "退款售后":
        if not order_no:
            missing.append("订单号")
        if not amount:
            missing.append("退款金额")
        if not any(keyword in text for keyword in ("原因", "重复", "未发货", "退货")):
            missing.append("退款原因")
    elif category == "登录异常":
        if not any(keyword in text for keyword in ("错误码", "验证码", "提示")):
            missing.append("报错提示或错误码")
        if not any(keyword.lower() in text.lower() for keyword in ("iOS", "Android", "浏览器", "客户端", "设备")):
            missing.append("设备与客户端版本")
        if not any(keyword in text for keyword in ("手机", "邮箱", "账号")):
            missing.append("可核验的账号信息")
    elif category == "发票问题":
        if not order_no and "批量" not in text:
            missing.append("订单号")
        if not any(keyword in text for keyword in ("抬头", "公司")):
            missing.append("发票抬头")
        if "税号" not in text:
            missing.append("纳税人识别号")
        if "@" not in text:
            missing.append("接收发票的邮箱")
    elif category == "物流配送":
        if not order_no:
            missing.append("订单号或运单号")
        if any(keyword in text for keyword in ("破损", "丢失")) and not any(
            keyword in text for keyword in ("照片", "图片", "凭证")
        ):
            missing.append("商品或外包装凭证")
    elif category == "服务投诉":
        if not any(keyword in text for keyword in ("要求", "希望", "诉求")):
            missing.append("期望的处理结果")
        missing.append("相关沟通记录")
    else:
        if not any(keyword in text for keyword in ("希望", "请问", "需要")):
            missing.append("期望的处理结果")
    return missing


def _summary(ticket: Dict[str, Any], category: str, order_no: Optional[str], amount: Optional[str]) -> str:
    detail = re.sub(r"\s+", " ", ticket["description"]).strip()
    if len(detail) > 86:
        detail = detail[:86] + "..."
    signals: List[str] = []
    if order_no:
        signals.append("订单 {0}".format(order_no))
    if amount:
        signals.append("金额 {0} 元".format(amount))
    prefix = "{0}工单".format(category)
    if signals:
        prefix += "（{0}）".format("，".join(signals))
    return "{0}：{1}".format(prefix, detail)


def analyze_ticket(ticket: Dict[str, Any]) -> Dict[str, Any]:
    text = "{0}\n{1}".format(ticket["title"], ticket["description"])
    scores = _category_scores(text)
    ranked = sorted(scores.items(), key=lambda item: len(item[1]), reverse=True)
    category = ranked[0][0] if ranked and ranked[0][1] else "其他咨询"
    category_hits = ranked[0][1] if ranked and ranked[0][1] else []
    second_score = len(ranked[1][1]) if len(ranked) > 1 else 0
    is_ambiguous = bool(category_hits) and second_score >= max(1, len(category_hits) - 1)

    order_no = _find_order_no(text)
    amount = _find_amount(text)
    risk_flags = [keyword for keyword in RISK_KEYWORDS if keyword in text]
    missing = _missing_information(category, text, order_no, amount)
    priority, priority_reason = _priority(text, category, amount)

    confidence = 0.56 + min(len(category_hits), 4) * 0.075
    confidence += 0.055 if order_no else 0
    confidence += 0.045 if amount else 0
    confidence += 0.035 if len(ticket["description"]) >= 70 else -0.06
    confidence -= 0.12 if is_ambiguous else 0
    confidence -= min(len(missing), 3) * 0.025
    confidence = round(max(0.42, min(0.96, confidence)), 2)

    can_auto = False
    action_type = "human_handoff"
    if category == "退款售后" and order_no and amount and not risk_flags and len(missing) == 0:
        can_auto = True
        action_type = "auto_refund_review"
        action = "校验支付流水与退款规则后，可模拟提交 {0} 元原路退款；正式执行前仍需人工确认。".format(amount)
    elif category == "发票问题" and order_no and not missing:
        can_auto = True
        action_type = "invoice_regeneration"
        action = "校验订单开票状态后，可模拟重新生成电子发票并发送至用户邮箱。"
    elif category == "登录异常" and not risk_flags and len(missing) <= 1:
        can_auto = True
        action_type = "self_service_recovery"
        action = "可引导用户执行账号校验和验证码重发；连续失败时自动转账号安全专员。"
    elif missing:
        action_type = "request_information"
        action = "暂不自动处理。先向用户补充收集：{0}；信息齐备后重新分析。".format("、".join(missing))
    elif risk_flags:
        action = "检测到风险信号“{0}”，建议由人工核验相关凭证并给出处理结论。".format("、".join(risk_flags))
    else:
        action = "当前结论不适合自动执行，建议由对应团队人工接管并记录最终处理依据。"

    evidence: List[str] = []
    if category_hits:
        evidence.append("命中分类关键词：{0}".format("、".join(category_hits)))
    else:
        evidence.append("未命中明确业务关键词，暂归入其他咨询")
    if order_no:
        evidence.append("识别到订单号：{0}".format(order_no))
    if amount:
        evidence.append("识别到交易金额：{0} 元".format(amount))
    evidence.append(priority_reason)
    if is_ambiguous:
        evidence.append("同时命中多个业务类型，存在分类歧义")

    completeness_status = "passed" if not missing else "warning"
    risk_status = "blocked" if risk_flags else "passed"
    match_status = "passed" if len(category_hits) >= 2 and not is_ambiguous else "warning"
    verification = [
        {
            "name": "信息完整性校验",
            "status": completeness_status,
            "detail": "关键字段完整" if not missing else "仍缺少：{0}".format("、".join(missing)),
        },
        {
            "name": "风险规则扫描",
            "status": risk_status,
            "detail": "未命中高风险规则" if not risk_flags else "命中：{0}".format("、".join(risk_flags)),
        },
        {
            "name": "历史案例规则匹配",
            "status": match_status,
            "detail": "与已知 {0} 案例特征一致".format(category)
            if match_status == "passed"
            else "相似案例证据有限，建议人工复核",
        },
    ]
    suggested_role, suggested_team = TEAM_RULES[category]
    return {
        "provider": "rules",
        "model": "local-rules-v1",
        "category": category,
        "priority": priority,
        "summary": _summary(ticket, category, order_no, amount),
        "confidence": confidence,
        "evidence": evidence,
        "suggested_role": suggested_role,
        "suggested_team": suggested_team,
        "can_auto_handle": can_auto,
        "action_type": action_type,
        "action_suggestion": action,
        "missing_information": missing,
        "verification": verification,
        "risk_flags": risk_flags,
    }
