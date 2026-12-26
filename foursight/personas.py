from typing import Any, Dict, List


PERSONA_DEFINITIONS = (
    {
        "id": "achiever",
        "title": "성과 추구형",
        "english": "Achiever",
        "focus": "방문객 유치 · 홍보 효과 · 성과 지표",
        "icon": "fa5s.trophy",
        "accent": "#B44932",
    },
    {
        "id": "optimizer",
        "title": "실속 중심형",
        "english": "Optimizer",
        "focus": "예산 효율 · 비용 대비 효과 · 운영 규모",
        "icon": "fa5s.calculator",
        "accent": "#8B5E34",
    },
    {
        "id": "creator",
        "title": "경험 창출형",
        "english": "Creator",
        "focus": "참여자 만족 · 독창성 · 프로그램 차별화",
        "icon": "fa5s.lightbulb",
        "accent": "#A54868",
    },
    {
        "id": "guardian",
        "title": "안정 운영형",
        "english": "Guardian",
        "focus": "실행 가능성 · 운영 안정성 · 위험 관리",
        "icon": "fa5s.shield-alt",
        "accent": "#4E6A63",
    },
)


def _won_label(value: Any) -> str:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or value <= 0:
        return "예산 정보 없음"
    if value % 10_000 == 0:
        return f"{int(value / 10_000):,}만원"
    return f"{int(value):,}원"


def analyze_briefing_by_persona(briefing: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Return four auditable viewpoints grounded only in one briefing payload."""
    payload = briefing.get("payload") or {}
    request = payload.get("request") or {}
    forecast = payload.get("forecast") or {}
    news_count = len(payload.get("news") or [])
    festival_count = len(payload.get("festivals") or [])
    target = request.get("target_audience") or "대상 지정 필요"
    theme = request.get("theme") or "주제 지정 필요"
    budget = _won_label(request.get("budget"))
    capacity = forecast.get("capacity") or 0
    forecast_range = forecast.get("range") or []

    if forecast.get("status") == "estimated" and len(forecast_range) >= 2:
        performance = (
            f"근거는 뉴스 {news_count}건·유사 행사 {festival_count}건이며, "
            f"예상 참여 범위는 {forecast_range[0]}~{forecast_range[1]}명입니다. "
            "홍보 전환율과 실제 참여율을 핵심 성과 지표로 추적하세요."
        )
    else:
        performance = (
            f"뉴스 {news_count}건·유사 행사 {festival_count}건을 확인했지만 프로그램 실적이 부족해 "
            "수치 예측은 보류했습니다. 먼저 예약·실참여·홍보 유입 기준을 확정하세요."
        )

    scale = f"승인 정원 {capacity}명" if capacity else "운영 정원 지정 필요"
    efficiency = (
        f"확인된 예산 상한은 {budget}, 현재 운영 기준은 {scale}입니다. "
        "프로그램별 비용·회차별 수용인원·참여 1인당 비용을 비교한 뒤 배분안을 결정하세요."
    )
    experience = (
        f"현재 기획 기준은 ‘{target}’ 대상 ‘{theme}’입니다. "
        "제안: 대표 체험 1개, 짧은 참여형 프로그램 1개, 공유 가능한 마무리 경험 1개로 차별화하고 "
        "만족도와 재방문 의향을 검증하세요."
    )
    source_errors = payload.get("source_errors") or {}
    source_state = "일부 수집 오류가 있어 원문 근거 재확인이 필요합니다" if source_errors else "등록된 수집 오류는 없습니다"
    approval_state = (
        "담당자 승인 완료 상태입니다"
        if briefing.get("status") == "approved"
        else "현재 검토 대기 상태이며 승인 전 기획서 생성은 차단됩니다"
    )
    safety = (
        f"{source_state}. {approval_state}. "
        "일정·인력·수용인원·예산과 현장 안전 책임자를 확정한 뒤 실행 단계로 전환하세요."
    )

    answers = (performance, efficiency, experience, safety)
    return [
        {**definition, "briefing_id": briefing.get("id"), "answer": answer}
        for definition, answer in zip(PERSONA_DEFINITIONS, answers)
    ]
