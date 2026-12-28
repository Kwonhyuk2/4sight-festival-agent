from typing import Any, Dict, List, Sequence


PERSONA_IDS = ("boost", "buddy", "lumi", "safe")

USER_PREFERENCE_QUESTIONS = (
    {
        "id": "success_metric",
        "text": "행사 성공을 판단할 때 가장 중요한 것은?",
        "options": (
            {"persona_id": "boost", "text": "방문객 유치와 홍보 성과"},
            {"persona_id": "buddy", "text": "예산 대비 효율"},
            {"persona_id": "lumi", "text": "참여자 만족과 체험 가치"},
            {"persona_id": "safe", "text": "안정적인 운영"},
        ),
    },
    {
        "id": "extra_budget",
        "text": "예산에 여유가 있다면 어디에 투자하시겠습니까?",
        "options": (
            {"persona_id": "boost", "text": "대외 홍보와 집객"},
            {"persona_id": "buddy", "text": "비용 절감과 자원 최적화"},
            {"persona_id": "lumi", "text": "독창적인 체험 프로그램"},
            {"persona_id": "safe", "text": "안전·인력·예비 계획"},
        ),
    },
    {
        "id": "similar_alternatives",
        "text": "대안이 비슷할 때 무엇을 우선하나요?",
        "options": (
            {"persona_id": "boost", "text": "유입 가능성이 높은 안"},
            {"persona_id": "buddy", "text": "비용 부담이 적은 안"},
            {"persona_id": "lumi", "text": "참여 경험이 풍부한 안"},
            {"persona_id": "safe", "text": "운영 위험이 낮은 안"},
        ),
    },
    {
        "id": "tight_schedule",
        "text": "일정이 촉박할 때 어떤 선택을 하시겠습니까?",
        "options": (
            {"persona_id": "boost", "text": "화제성 높은 핵심 프로그램에 집중"},
            {"persona_id": "buddy", "text": "비용과 인력 범위에서 가능한 구성부터 확정"},
            {"persona_id": "lumi", "text": "대표 경험의 품질을 지키도록 범위를 재설계"},
            {"persona_id": "safe", "text": "일정 위험을 줄이도록 규모와 변수를 축소"},
        ),
    },
    {
        "id": "report_metric",
        "text": "성과 보고에서 가장 먼저 확인할 지표는?",
        "options": (
            {"persona_id": "boost", "text": "방문·신규 유입·홍보 도달"},
            {"persona_id": "buddy", "text": "예산 집행·단위비용·자원 효율"},
            {"persona_id": "lumi", "text": "만족도·체험 참여·재방문 의향"},
            {"persona_id": "safe", "text": "사고·민원·운영 차질·대응 기록"},
        ),
    },
    {
        "id": "unexpected_change",
        "text": "예상하지 못한 변수가 생기면 어떻게 대응하시겠습니까?",
        "options": (
            {"persona_id": "boost", "text": "새로운 홍보·참여 기회로 전환"},
            {"persona_id": "buddy", "text": "영향과 비용을 계산해 효율적인 대안 선택"},
            {"persona_id": "lumi", "text": "참여 경험을 해치지 않는 새로운 방식 설계"},
            {"persona_id": "safe", "text": "위험을 먼저 차단하고 예비 시나리오 실행"},
        ),
    },
)


def rank_personas_from_answers(answers: Sequence[Any]) -> List[Dict[str, Any]]:
    if len(answers) != len(USER_PREFERENCE_QUESTIONS):
        raise ValueError("사용자 성향 질문 6개에 모두 답해 주세요.")
    normalized = []
    for answer in answers:
        values = answer if isinstance(answer, (list, tuple, set)) else [answer]
        selected = []
        for value in values:
            persona_id = str(value).strip()
            if persona_id and persona_id not in selected:
                selected.append(persona_id)
        normalized.append(selected)
    if any(not selected for selected in normalized):
        raise ValueError("사용자 성향 질문 6개에 모두 답해 주세요.")
    if any(persona_id not in PERSONA_IDS for selected in normalized for persona_id in selected):
        raise ValueError("유효하지 않은 사용자 성향 응답이 포함되어 있습니다.")

    counts = {persona_id: 0 for persona_id in PERSONA_IDS}
    last_selected = {persona_id: -1 for persona_id in PERSONA_IDS}
    for index, selected in enumerate(normalized):
        for persona_id in selected:
            counts[persona_id] += 1
            last_selected[persona_id] = index

    ordered = sorted(
        PERSONA_IDS,
        key=lambda persona_id: (
            -counts[persona_id],
            -last_selected[persona_id],
            PERSONA_IDS.index(persona_id),
        ),
    )
    return [
        {
            "persona_id": persona_id,
            "rank": index + 1,
            "score": counts[persona_id],
            "tie_break": "동점 시 뒤쪽 질문의 최근 선택을 우선",
        }
        for index, persona_id in enumerate(ordered)
    ]


def empty_user_preference_profile() -> Dict[str, Any]:
    return {
        "completed": False,
        "answers": [],
        "ranking": [
            {"persona_id": persona_id, "rank": index + 1, "score": 0, "tie_break": "미진단 기본 순서"}
            for index, persona_id in enumerate(PERSONA_IDS)
        ],
    }
