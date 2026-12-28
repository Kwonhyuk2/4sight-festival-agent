from copy import deepcopy
from typing import Any, Dict, List, Sequence


PERSONA_DEFINITIONS = (
    {
        "id": "boost",
        "title": "부스트",
        "type": "도전자",
        "thinking": "확장적 사고",
        "question": "어떻게 하면 더 많은 사람이 참여하고 싶어 할까?",
        "evidence": "목표 참가자 수 · 모집 계획 | 홍보 채널 · 프로그램 매력도",
        "steps": ["참여할 대상 파악", "참여를 가로막는 요인 찾기", "새로운 홍보 방법 탐색", "추가 참여 인원 추정"],
        "criterion": "참여 확대 가능성",
        "preference": "접근성과 화제성이 높은 안을 선호",
        "check": "예상 수요를 과대평가하지 않았나?",
        "icon": "fa5s.bullhorn",
        "accent": "#2166B5",
    },
    {
        "id": "buddy",
        "title": "버디",
        "type": "현실주의자",
        "thinking": "논리적 사고",
        "question": "지금 가진 예산과 인력으로 실제로 운영할 수 있을까?",
        "evidence": "세부 예산안 · 예상 비용 | 가용 인력 · 추가 발생 비용",
        "steps": ["가용 예산과 인력 확인", "필요 비용과 인원 산정", "부족한 자원과 추가 비용 파악", "투입 대비 효과 비교"],
        "criterion": "실행 가능성",
        "preference": "비용 대비 효과가 큰 안을 선호",
        "check": "비용을 줄이다 핵심 체험이 빠졌나?",
        "icon": "fa5s.calculator",
        "accent": "#087D63",
    },
    {
        "id": "lumi",
        "title": "루미",
        "type": "상상가",
        "thinking": "창의적 사고",
        "question": "행사가 끝난 뒤 참여자는 어떤 장면을 기억할까?",
        "evidence": "프로그램 구성 · 체험 방식 | 참여 순서 · 준비물",
        "steps": ["참여자의 기대 파악", "입장부터 퇴장까지 따라가기", "몰입이 끊기는 순간 찾기", "직접 참여할 활동 설계"],
        "criterion": "참여 경험과 차별성",
        "preference": "함께 만들고 교류하는 안을 선호",
        "check": "준비 시간과 운영 난이도는 적절한가?",
        "icon": "fa5s.lightbulb",
        "accent": "#7440B9",
    },
    {
        "id": "safe",
        "title": "세이프",
        "type": "수호자",
        "thinking": "예방적 사고",
        "question": "계획이 어긋나면 어떤 문제가 생길 수 있을까?",
        "evidence": "장소 수용 인원 · 회차별 인원 | 입퇴장 동선 · 우천 대응 계획",
        "steps": ["장소와 운영 환경 확인", "혼잡과 우천 상황 가정", "발생 가능성과 피해 규모 평가", "예방책과 비상 대응안 마련"],
        "criterion": "운영 안정성",
        "preference": "위험을 미리 통제할 수 있는 안을 선호",
        "check": "대응 가능한 위험 때문에 포기한 건 없나?",
        "icon": "fa5s.shield-alt",
        "accent": "#B44B0C",
    },
)

EDITABLE_PERSONA_FIELDS = ("title", "type", "thinking", "question", "evidence", "criterion", "preference", "check")


def default_persona_definitions() -> List[Dict[str, Any]]:
    return deepcopy(list(PERSONA_DEFINITIONS))


def normalize_persona_definitions(definitions: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if len(definitions) != len(PERSONA_DEFINITIONS):
        raise ValueError("페르소나 기준정보는 4개여야 합니다.")
    normalized = []
    for supplied, default in zip(definitions, PERSONA_DEFINITIONS):
        if supplied.get("id") != default["id"]:
            raise ValueError("페르소나 식별자는 변경할 수 없습니다.")
        item = deepcopy(default)
        for field in EDITABLE_PERSONA_FIELDS:
            value = str(supplied.get(field, "")).strip()
            if not value:
                raise ValueError(f"{default['title']}의 {field} 항목을 입력해 주세요.")
            item[field] = value
        steps = supplied.get("steps")
        if not isinstance(steps, list) or len(steps) != 4 or not all(str(step).strip() for step in steps):
            raise ValueError(f"{default['title']}의 분석 단계 4개를 입력해 주세요.")
        item["steps"] = [str(step).strip() for step in steps]
        normalized.append(item)
    return normalized


def _won_label(value: Any) -> str:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or value <= 0:
        return "예산 정보 없음"
    if value % 10_000 == 0:
        return f"{int(value / 10_000):,}만원"
    return f"{int(value):,}원"


def analyze_briefing_by_persona(
    briefing: Dict[str, Any], definitions: Sequence[Dict[str, Any]] = PERSONA_DEFINITIONS
) -> List[Dict[str, Any]]:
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

    answers = {
        "boost": performance,
        "buddy": efficiency,
        "lumi": experience,
        "safe": safety,
    }
    return [
        {
            **definition,
            "rank": index + 1,
            "briefing_id": briefing.get("id"),
            "answer": answers[definition["id"]],
        }
        for index, definition in enumerate(definitions)
    ]
