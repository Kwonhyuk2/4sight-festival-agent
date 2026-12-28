import re
from typing import Any, Dict

from .personas import analyze_briefing_by_persona
from .service import FestivalAgentService


class ConversationOrchestrator:
    """Deterministic MVP router. It keeps approval actions explicit and auditable."""

    def __init__(self, service: FestivalAgentService):
        self.service = service

    def handle(self, message: str) -> Dict[str, Any]:
        text = message.strip()
        briefing_match = re.search(r"브리핑\s*#?(\d+)", text)

        if "브리핑" in text and any(word in text for word in ("보여", "조회", "오늘", "아침")) and not briefing_match:
            briefing = self.service.latest_briefing()
            if not briefing:
                return {"action": "empty", "message": "아직 생성된 브리핑이 없습니다.", "data": None}
            definitions = self.service.get_persona_definitions()
            profile = self.service.get_user_preference_profile()
            definitions_by_id = {definition["id"]: definition for definition in definitions}
            ordered_definitions = [
                definitions_by_id[item["persona_id"]]
                for item in profile["ranking"]
            ]
            return {
                "action": "show_briefing",
                "message": briefing["summary"],
                "data": briefing,
                "personas": analyze_briefing_by_persona(
                    briefing, ordered_definitions
                ),
                "user_preference": profile,
            }

        if "승인" in text:
            if not briefing_match:
                return {
                    "action": "clarify",
                    "message": "승인할 브리핑 번호를 입력해 주세요. 예: ‘브리핑 1 승인’",
                    "data": None,
                }
            positive_approval = re.fullmatch(
                r"\s*브리핑\s*#?\d+\s*(?:을|를)?\s*승인(?:해(?:줘|주세요)?|합니다|할게요?)?"
                r"(?:\s*하고\s*(?:기획서|기획안).*)?\s*",
                text,
            )
            if not positive_approval:
                return {"action": "approval_declined", "message": "브리핑을 승인하지 않았습니다.", "data": None}
            briefing_id = int(briefing_match.group(1))
            approved = self.service.approve_briefing(briefing_id, "대화형 오케스트레이터 사용자")
            if any(word in text for word in ("기획서", "기획안", "만들")):
                plan = self.service.create_plan(briefing_id)
                return {"action": "plan_created", "message": "승인된 근거로 기획서를 생성했습니다.", "data": plan}
            return {"action": "approved", "message": "브리핑을 승인했습니다.", "data": approved}

        if "기획서" in text or "기획안" in text:
            if not briefing_match:
                return {"action": "clarify", "message": "기획서의 근거가 될 브리핑 번호를 알려주세요.", "data": None}
            plan = self.service.create_plan(int(briefing_match.group(1)))
            return {"action": "plan_created", "message": "기획서를 생성했습니다.", "data": plan}

        return {
            "action": "help",
            "message": "‘오늘 아침 브리핑 보여줘’, ‘브리핑 1 승인’, ‘브리핑 1 승인하고 기획서 만들어줘’처럼 요청할 수 있습니다.",
            "data": None,
        }
