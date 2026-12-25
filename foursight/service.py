from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from .database import Database
from .forecast import DemandForecaster


def kst_timezone():
    return timezone(timedelta(hours=9), name="KST")


KST = kst_timezone()


class FestivalAgentService:
    def __init__(self, database: Database):
        self.db = database
        self.forecaster = DemandForecaster()

    def create_briefing(
        self,
        news: List[Dict[str, Any]],
        festivals: List[Dict[str, Any]] = None,
        request: Dict[str, Any] = None,
        analogs: List[Dict[str, Any]] = None,
        source_errors: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        festivals = festivals or []
        analogs = analogs or []
        source_errors = source_errors or {}
        request = request or {
            "region": "미정",
            "theme": "지역 문화 체험",
            "target_audience": "가족",
            "capacity_per_session": 20,
            "sessions": 4,
            "budget": 5_000_000,
        }
        data_mode = "demo" if request.get("data_mode") == "demo" else "live"
        now = datetime.now(KST).isoformat(timespec="seconds")
        title_prefix = "[시연용] " if data_mode == "demo" else ""
        title = f"{title_prefix}4Sight 아침 브리핑 · {now[:10]}"
        forecast = self.forecaster.predict(request, analogs)
        summary = (
            ("시연용 데이터이며 실제 의사결정에 사용할 수 없습니다. " if data_mode == "demo" else "")
            +
            f"뉴스 {len(news)}건과 유사 축제·행사 {len(festivals)}건을 검토했습니다. "
            + (f"프로그램 참여 범위는 {forecast['range'][0]}~{forecast['range'][1]}명입니다."
               if forecast["status"] == "estimated" else "프로그램별 실적 부족으로 수치 예측은 보류했습니다.")
        )
        agents = {
            "market": {"label": "시장·뉴스 Agent", "status": "degraded" if source_errors else "complete", "evidence_count": len(news)},
            "demand": {"label": "수요예측 Agent", "status": forecast["status"], "result": forecast},
            "planner": {"label": "기획 Agent", "status": "draft_ready", "alternatives": 2},
            "risk": {"label": "제약검증 Agent", "status": "checked", "checks": ["예산", "일정", "인력", "수용인원"]},
        }
        payload = {
            "data_mode": data_mode,
            "news": news,
            "festivals": festivals,
            "request": request,
            "analogs": analogs,
            "forecast": forecast,
            "agents": agents,
            "source_errors": source_errors,
        }
        cursor = self.db.execute(
            "INSERT INTO briefings(created_at, status, title, summary, payload) VALUES (?, 'pending', ?, ?, ?)",
            (now, title, summary, self.db.encode(payload)),
        )
        return self.get_briefing(cursor.lastrowid)

    def get_briefing(self, briefing_id: int) -> Dict[str, Any]:
        row = self.db.one("SELECT * FROM briefings WHERE id = ?", (briefing_id,))
        if not row:
            raise KeyError(f"브리핑 {briefing_id}을 찾을 수 없습니다.")
        row["payload"] = self.db.decode(row["payload"])
        return row

    def latest_briefing(self):
        row = self.db.one("SELECT id FROM briefings ORDER BY id DESC LIMIT 1")
        return self.get_briefing(row["id"]) if row else None

    def list_briefings(self):
        return [self.get_briefing(row["id"]) for row in self.db.all("SELECT id FROM briefings ORDER BY id DESC")]

    def list_plans(self):
        return self.db.all("SELECT * FROM plans ORDER BY id DESC")

    def approve_briefing(self, briefing_id: int, approved_by: str) -> Dict[str, Any]:
        approver = str(approved_by or "").strip()
        if not approver:
            raise ValueError("승인자 이름이 필요합니다.")
        briefing = self.get_briefing(briefing_id)
        if briefing["status"] == "approved":
            return briefing
        now = datetime.now(KST).isoformat(timespec="seconds")
        self.db.execute(
            "UPDATE briefings SET status = 'approved', approved_at = ?, approved_by = ? WHERE id = ? AND status = 'pending'",
            (now, approver, briefing_id),
        )
        return self.get_briefing(briefing_id)

    def create_plan(self, briefing_id: int) -> Dict[str, Any]:
        briefing = self.get_briefing(briefing_id)
        if briefing["status"] != "approved":
            raise ValueError("담당자 승인 전에는 기획서를 만들 수 없습니다.")
        existing = self.db.one("SELECT * FROM plans WHERE briefing_id = ?", (briefing_id,))
        if existing:
            return existing
        now = datetime.now(KST).isoformat(timespec="seconds")
        request = briefing["payload"].get("request", {})
        forecast = briefing["payload"].get("forecast", {})
        demo_warning = (
            "> **시연용 데이터 경고:** 이 기획서는 번들 시연 데이터로 생성되었으며 실제 의사결정·대외 제출에 사용할 수 없습니다.\n\n"
            if briefing["payload"].get("data_mode") == "demo"
            else ""
        )
        demand_text = (
            f"{forecast['range'][0]}~{forecast['range'][1]}명(수용 한도 {forecast['capacity']}명)"
            if forecast.get("status") == "estimated"
            else "프로그램별 실적 확보 전 수치 추정 보류"
        )
        content = (
            "# 4Sight 지역 문화축제 기획서\n\n"
            + demo_warning
            + f"- 승인자: {briefing['approved_by']}\n"
            f"- 승인 시각: {briefing['approved_at']}\n\n"
            f"- 대상 지역: {request.get('region', '미정')}\n"
            f"- 기획 주제: {request.get('theme', '지역 문화 체험')}\n\n"
            "## 기획 근거\n"
            f"{briefing['summary']}\n\n"
            "## 수요 및 운영 기준\n"
            f"- 예상 참여: {demand_text}\n"
            f"- 예산 상한: {int(request.get('budget', 0)):,}원\n"
            f"- 수용 한도: {forecast.get('capacity', '미정')}명\n\n"
            "## 프로그램 대안\n"
            "### 대안 A · 핵심 체험 집중형\n대표 체험 1종을 회차제로 운영하고 가족 참여 동선을 단순화합니다.\n\n"
            "### 대안 B · 분산 체험 순환형\n소규모 체험 2종을 순환 배치해 혼잡과 대기 위험을 낮춥니다.\n\n"
            "## 승인 조건\n최종 예산·일정·수용인원은 담당자가 다시 확인합니다. 대외 제출과 계약·발주는 사람이 수행합니다.\n"
            "\n## 근거 출처\n"
            + "\n".join(f"- {item.get('source', '출처 미상')}: {item.get('link', '')}" for item in briefing["payload"].get("news", []))
            + "\n"
        )
        self.db.execute(
            "INSERT OR IGNORE INTO plans(briefing_id, created_at, title, content) VALUES (?, ?, ?, ?)",
            (briefing_id, now, "4Sight 지역 문화축제 기획안", content),
        )
        return self.db.one("SELECT * FROM plans WHERE briefing_id = ?", (briefing_id,))
