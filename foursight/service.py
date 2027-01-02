from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from .database import Database
from .forecast import DemandForecaster
from .personas import default_persona_definitions, normalize_persona_definitions
from .user_preferences import empty_user_preference_profile, rank_personas_from_answers


def kst_timezone():
    return timezone(timedelta(hours=9), name="KST")


KST = kst_timezone()


def missing_collection_evidence(payload):
    return bool(payload.get("source_errors") and not payload.get("news") and not payload.get("festivals"))


def ambiguous_festival_names(festivals):
    counts = Counter(str(row.get("name") or "").strip() for row in festivals)
    return {name for name, count in counts.items() if name and count > 1}


class FestivalAgentService:
    def __init__(self, database: Database):
        self.db = database
        self.forecaster = DemandForecaster()

    def get_persona_definitions(self) -> List[Dict[str, Any]]:
        row = self.db.one("SELECT value FROM settings WHERE key = ?", ("persona_definitions",))
        if not row:
            return default_persona_definitions()
        try:
            return normalize_persona_definitions(self.db.decode(row["value"]))
        except (TypeError, ValueError):
            return default_persona_definitions()

    def save_persona_definitions(self, definitions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        normalized = normalize_persona_definitions(definitions)
        self.db.execute(
            "INSERT INTO settings(key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            ("persona_definitions", self.db.encode(normalized)),
        )
        return normalized

    def get_user_preference_profile(self) -> Dict[str, Any]:
        row = self.db.one("SELECT value FROM settings WHERE key = ?", ("user_preference_profile",))
        if not row:
            return empty_user_preference_profile()
        try:
            profile = self.db.decode(row["value"])
            ranking = rank_personas_from_answers(profile.get("answers") or [])
        except (TypeError, ValueError):
            return empty_user_preference_profile()
        return {"completed": True, "answers": list(profile["answers"]), "ranking": ranking}

    def save_user_preference_answers(self, answers: List[str]) -> Dict[str, Any]:
        ranking = rank_personas_from_answers(answers)
        profile = {"completed": True, "answers": list(answers), "ranking": ranking}
        self.db.execute(
            "INSERT INTO settings(key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            ("user_preference_profile", self.db.encode(profile)),
        )
        return profile

    def create_briefing(
        self,
        news: List[Dict[str, Any]],
        festivals: List[Dict[str, Any]] = None,
        request: Dict[str, Any] = None,
        analogs: List[Dict[str, Any]] = None,
        source_errors: Dict[str, Any] = None,
        verified_at: Optional[str] = None,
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
        now = verified_at or datetime.now(KST).isoformat(timespec="seconds")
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
        if verified_at:
            payload["verified_at"] = verified_at
            title = f"4Sight 공식 일정·뉴스 검증 브리핑 · {verified_at[:10]}"
            cursor = self.db.execute(
                "INSERT INTO briefings(created_at, status, title, summary, payload) "
                "SELECT ?, 'pending', ?, ?, ? WHERE NOT EXISTS "
                "(SELECT 1 FROM briefings WHERE julianday(created_at) >= julianday(?) "
                "AND COALESCE(json_extract(payload, '$.data_mode'), 'live') <> 'demo' "
                "AND json_array_length(payload, '$.festivals') > 0)",
                (now, title, summary, self.db.encode(payload), verified_at),
            )
            if cursor.rowcount and cursor.lastrowid is not None:
                return self.get_briefing(cursor.lastrowid)
            existing = self.latest_briefing()
            if existing is not None:
                return existing
            raise RuntimeError("검증 브리핑 저장 결과를 확인할 수 없습니다.")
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
        briefings = self.list_briefings()
        return briefings[0] if briefings else None

    def list_briefings(self):
        briefings = self.db.all("SELECT * FROM briefings ORDER BY id DESC")
        for row in briefings:
            row["payload"] = self.db.decode(row["payload"])
        if briefings:
            # Keep usable live evidence current even if a bundled snapshot was never needed.
            latest = briefings[0]["payload"]
            if latest.get("data_mode") == "demo" or missing_collection_evidence(latest):
                for index, row in enumerate(briefings[1:], 1):
                    payload = row["payload"]
                    if payload.get("data_mode") != "demo" and payload.get("festivals"):
                        briefings.insert(0, briefings.pop(index))
                        break
        return briefings

    def list_plans(self):
        return self.db.all("SELECT * FROM plans ORDER BY id DESC")

    def set_briefing_festival_selection(
        self, briefing_id: int, festival_names: List[str]
    ) -> Dict[str, Any]:
        briefing = self.get_briefing(briefing_id)
        if briefing["status"] != "pending":
            raise ValueError("검토 대기 중인 브리핑에서만 축제를 선택할 수 있습니다.")
        festivals = briefing["payload"].get("festivals") or []
        available = {str(item.get("name") or "").strip() for item in festivals}
        selected_names = []
        for festival_name in festival_names:
            selected_name = str(festival_name or "").strip()
            if selected_name and selected_name not in selected_names:
                selected_names.append(selected_name)
        if any(selected_name not in available for selected_name in selected_names):
            raise ValueError("수집된 축제 검색 결과에서 선택해 주세요.")
        if ambiguous_festival_names(festivals).intersection(selected_names):
            raise ValueError("동명 축제가 여러 건이라 승인 대상을 구분할 수 없습니다.")
        briefing["payload"]["selected_festival_names"] = selected_names
        briefing["payload"].pop("selected_festival_name", None)
        self.db.execute(
            "UPDATE briefings SET payload = ? WHERE id = ? AND status = 'pending'",
            (self.db.encode(briefing["payload"]), briefing_id),
        )
        return self.get_briefing(briefing_id)

    def select_briefing_festival(self, briefing_id: int, festival_name: str) -> Dict[str, Any]:
        return self.set_briefing_festival_selection(briefing_id, [festival_name])

    def approve_briefing(self, briefing_id: int, approved_by: str) -> Dict[str, Any]:
        approver = str(approved_by or "").strip()
        if not approver:
            raise ValueError("승인자 이름이 필요합니다.")
        briefing = self.get_briefing(briefing_id)
        if briefing["status"] == "approved":
            return briefing
        if missing_collection_evidence(briefing["payload"]):
            raise ValueError("수집 실패로 검토할 근거가 없습니다. 자료를 다시 수집해 주세요.")
        festivals = briefing["payload"].get("festivals") or []
        selected_names = briefing["payload"].get("selected_festival_names") or []
        if not selected_names and briefing["payload"].get("selected_festival_name"):
            selected_names = [briefing["payload"]["selected_festival_name"]]
        if ambiguous_festival_names(festivals).intersection(selected_names):
            raise ValueError("동명 축제가 여러 건이라 승인 대상을 구분할 수 없습니다.")
        if len(festivals) > 1 and not selected_names:
            raise ValueError("승인할 축제를 선택한 뒤 승인해 주세요.")
        now = datetime.now(KST).isoformat(timespec="seconds")
        self.db.execute(
            "UPDATE briefings SET status = 'approved', approved_at = ?, approved_by = ? WHERE id = ? AND status = 'pending'",
            (now, approver, briefing_id),
        )
        return self.get_briefing(briefing_id)

    def render_plan_content(self, briefing: Dict[str, Any]) -> str:
        """Render every approved plan with the same auditable 4Sight format."""
        payload = briefing["payload"]
        request = payload.get("request", {})
        forecast = payload.get("forecast", {})
        news = payload.get("news", [])
        festivals = payload.get("festivals", [])
        analogs = [row for row in payload.get("analogs", []) if row.get("program_attendance") is not None]
        region = request.get("region") or "미정"
        theme = request.get("theme") or "지역 문화 체험"
        target = request.get("target_audience") or "미정"
        selected_festival_names = payload.get("selected_festival_names") or []
        if not selected_festival_names and payload.get("selected_festival_name"):
            selected_festival_names = [payload["selected_festival_name"]]
        selected_festival_name = ", ".join(selected_festival_names) or "단일 후보 또는 미지정"
        sessions = int(request.get("sessions") or 0)
        per_session = int(request.get("capacity_per_session") or 0)
        budget_value = request.get("budget")
        budget_text = f"{int(budget_value):,}원" if budget_value is not None else "미정"
        theme_key = theme.lower()
        if "친환경" in theme_key or "에코" in theme_key:
            concept_statement = "지역 자원순환과 가족 참여를 연결한 친환경 생활문화 축제"
            program_rows = (
                "| 1 | 순환 체험소 | 업사이클링 제작 체험 | 가족·아동 | 재료·안전도구 확정 필요 |\n"
                "| 2 | 로컬 그린마켓 | 지역 생산자·창작자 판매와 이야기 | 전 연령 | 참여 셀러 모집 필요 |\n"
                "| 3 | 에코 미션투어 | 행사장 순환형 스탬프 미션 | 가족 | 동선·리워드 확정 필요 |\n"
            )
        elif "겨울" in theme_key or "야간" in theme_key or "빛" in theme_key:
            concept_statement = "빛과 체류 경험을 결합한 가족형 야간 축제"
            program_rows = (
                "| 1 | 빛의 산책 | 조명 오브제와 이야기형 관람 동선 | 가족·전 연령 | 전기·야간 안전 검토 필요 |\n"
                "| 2 | 가족 미션라운드 | 구간별 참여 미션과 기념 기록 | 가족 | 회차별 키트 수량 확정 필요 |\n"
                "| 3 | 야간 로컬마켓 | 지역 먹거리·공예 판매와 소규모 공연 | 전 연령 | 셀러·공연자 섭외 필요 |\n"
            )
        elif "전통" in theme_key or "문화" in theme_key:
            concept_statement = "지역의 전통 이야기를 가족 체험과 공연으로 재해석한 참여형 문화축제"
            program_rows = (
                "| 1 | 전통 기술 체험소 | 공예·놀이·복식 중 핵심 체험 | 가족·아동 | 종목·강사 확정 필요 |\n"
                "| 2 | 이야기 마당 | 지역 설화와 전통공연 해설 | 전 연령 | 출연진·대본 확정 필요 |\n"
                "| 3 | 가족 문화 미션 | 장소별 체험을 잇는 순환형 미션 | 가족 | 동선·리워드 확정 필요 |\n"
            )
        else:
            concept_statement = f"{target}이 지역의 문화자원을 직접 경험하는 참여형 축제"
            program_rows = (
                "| 1 | 대표 체험소 | 주제 기반 핵심 참여 프로그램 | 핵심 대상 | 세부 콘텐츠 확정 필요 |\n"
                "| 2 | 지역 이야기 무대 | 지역 창작자·주민 참여 프로그램 | 전 연령 | 출연진 확정 필요 |\n"
                "| 3 | 순환 미션 | 행사장 체류와 분산을 돕는 참여 동선 | 가족 | 동선·리워드 확정 필요 |\n"
            )
        capacity = forecast.get("capacity") or (sessions * per_session) or "미정"
        demand_range = forecast.get("range") or []
        point = forecast.get("point")
        if forecast.get("status") == "estimated" and len(demand_range) == 2:
            demand_text = f"{demand_range[0]}~{demand_range[1]}명"
            point_text = f"{point}명"
            capacity_note = (
                "예측 상단이 운영 정원에 도달하므로 예약 상한과 현장 대기 통제가 필요"
                if isinstance(capacity, int) and demand_range[1] >= capacity
                else "예측 범위가 운영 정원 안에 있어 승인 정원 기준으로 운영 가능"
            )
        else:
            demand_text = "프로그램 실적 확보 전 추정 보류"
            point_text = "산정 보류"
            capacity_note = "실제 프로그램 참여 실적 확보 후 수요·정원 재검토 필요"
        demo_warning = (
            "> **시연용 데이터 경고:** 이 기획서는 시연 데이터로 생성되었으며 실제 의사결정·대외 제출에 사용할 수 없습니다.\n\n"
            if payload.get("data_mode") == "demo"
            else ""
        )
        verified_at = payload.get("verified_at")
        benchmark_section = ""
        if verified_at:
            selected_rows = [row for row in festivals if row.get("name") in selected_festival_names]
            if len(festivals) == 1 and not selected_festival_names:
                selected_rows = festivals
                selected_festival_name = festivals[0]["name"]
            ids = {row["festival_id"] for row in selected_rows}
            news = [item for item in news if ids.intersection(item.get("related_festival_ids", []))]
            benchmark_section = (
                "### 공식 발표 일정과 운영 벤치마크\n\n"
                f"자료 확인 시점: {verified_at.replace('T', ' ')}. 아래는 비교 축제의 발표 일정이며, 본 기획의 실행 일정은 미정입니다.\n\n"
            )
            for row in selected_rows:
                benchmark_section += (
                    f"- **{row['name']}** · {row['start_date']} ~ {row['end_date']} · {row['venue']} · {row['organizer']}\n"
                    f"  - 공식 발표: [{row['description']}]({row['source_url']})\n"
                    f"  - 기획 반영 제안: {row['planning_note']}\n"
                )
                for document in row.get("documents", []):
                    benchmark_section += f"  - [{document['title']}]({document['url']})\n"
            benchmark_section += "\n"
        sources = "\n".join(
            (f"- [{item['title']}]({item['link']}) · {item['source']} · {item['published_at'][:10]} — {item['summary']}"
             if verified_at else f"- {item.get('source', '출처 미상')}: {item.get('link') or item.get('source_url') or '링크 정보 없음'}")
            for item in news
        ) or "- 뉴스 출처 없음"
        return (
            "# 4Sight 표준 축제기획서 v1.0\n\n"
            + demo_warning
            + "| 문서 통제 | 내용 |\n|---|---|\n"
            + f"| 문서번호 | FS-PLAN-{briefing['id']:04d} |\n"
            + f"| 문서상태 | 승인본 |\n| 연결 브리핑 | #{briefing['id']} |\n"
            + f"| 승인자 | {briefing['approved_by']} |\n| 승인 시각 | {briefing['approved_at']} |\n"
            + f"| 데이터 구분 | {'시연용' if payload.get('data_mode') == 'demo' else '수집 데이터'} |\n\n"
            + "## 0. 행사 컨셉과 4Sight 담당 범위\n\n"
            + f"> **행사 컨셉:** {concept_statement}\n\n"
            + "| 구분 | 4Sight가 담당하는 기획 업무 | 주최기관·현장 담당 업무 |\n|---|---|---|\n"
            + "| 역할 원칙 | 데이터·수요·프로그램·위험·승인자료 기획 | 현장 계약·발주·안전 최종책임은 주최기관 |\n"
            + "| 사전기획 | 뉴스·공공행사·실제 참여 실적 조사, 수요 범위·정원 설계 | 장소 확보, 허가, 보험, 예산·조달 확정 |\n"
            + "| 프로그램 | 컨셉, 프로그램 구성안, 회차·대기 운영 기준 제안 | 강사·출연진·셀러 계약과 현장 실행 |\n"
            + "| 위험관리 | 혼잡·수요·예산·근거 부족 위험 체크리스트 | 법정 안전계획 승인, 의료·경비·비상대응 배치 |\n"
            + "| 산출물 | 브리핑, 수요·정원안, 프로그램안, 승인 기획서 | 최종 실행계획서, 계약서, 현장 운영일지 |\n\n"
            + "## 1. 의사결정 요약\n\n"
            + "| 항목 | 확정 내용 |\n|---|---|\n"
            + f"| 대상 지역 | {region} |\n| 기획 주제 | {theme} |\n| 핵심 대상 | {target} |\n"
            + f"| 선택·승인 축제 | {selected_festival_name} |\n"
            + f"| 승인 예산 상한 | {budget_text} |\n| 의사결정 | 승인 브리핑을 기준으로 상세 설계 착수 |\n\n"
            + "## 2. 기획 배경과 근거\n\n"
            + f"{briefing['summary']}\n\n"
            + "| 근거 유형 | 확인 건수 | 사용 원칙 |\n|---|---:|---|\n"
            + f"| 시장·뉴스 | {len(news)}건 | 환경·이슈 파악 |\n"
            + f"| 공공 축제·행사 | {len(festivals)}건 | 일정·장소 참고 |\n"
            + f"| 프로그램 실제 참여 | {len(analogs)}건 | 수요 범위 산정 |\n\n"
            + benchmark_section
            + "## 3. 수요·수용 계획\n\n"
            + "| 관리 항목 | 기준 |\n|---|---|\n"
            + f"| 예상 참여 범위 | {demand_text} |\n| 기준 수요 | {point_text} |\n"
            + f"| 수용 한도 | {capacity}명 |\n| 회차 구성 | 회차당 {per_session or '미정'}명 × {sessions or '미정'}회 |\n"
            + f"| 운영 판단 | {capacity_note} |\n\n"
            + "## 4. 프로그램 구성안\n\n"
            + f"**기획 방향:** {concept_statement}\n\n"
            + "| 순번 | 제안 프로그램 | 기획 내용 | 주요 대상 | 실행 전 확정사항 |\n|---:|---|---|---|---|\n"
            + program_rows
            + "\n### 운영 대안 비교\n\n"
            + "| 구분 | 대안 A · 핵심 체험 집중형 | 대안 B · 분산 체험 순환형 |\n|---|---|---|\n"
            + "| 구성 | 대표 체험 1종을 회차제로 운영 | 소규모 체험 2종을 순환 운영 |\n"
            + "| 장점 | 참여 동선과 안내가 단순 | 혼잡과 대기 분산 |\n"
            + "| 검토사항 | 단일 프로그램 집중 위험 | 운영 인력·공간 분산 필요 |\n"
            + "| 선택 | 담당자 상세설계 단계에서 확정 | 담당자 상세설계 단계에서 확정 |\n\n"
            + "## 5. 운영 계획\n\n"
            + "| 운영 요소 | 현재 기준 | 확정 책임 |\n|---|---|---|\n"
            + f"| 운영 규모 | 회차당 {per_session or '미정'}명, 총 {sessions or '미정'}회 | 행사기획 담당자 |\n"
            + "| 장소·동선 | 지정 필요 | 현장운영 담당자 |\n| 운영 인력 | 지정 필요 | 행사기획 담당자 |\n"
            + "| 안전·대기 대응 | 정원 통제와 비상 동선 수립 필요 | 안전관리 담당자 |\n\n"
            + "## 6. 예산 통제\n\n"
            + "| 항목 | 통제 기준 |\n|---|---|\n"
            + f"| 예산 상한 | {budget_text} |\n| 세부 배분 | 견적 확보 후 지정 필요 |\n"
            + "| 집행 원칙 | 승인 상한 초과 금지, 계약·발주는 사람이 수행 |\n\n"
            + "## 7. 위험관리\n\n"
            + "| 위험 | 현재 상태 | 대응 기준 |\n|---|---|---|\n"
            + f"| 수요 초과 | {'주의' if forecast.get('status') == 'estimated' and isinstance(capacity, int) and demand_range and demand_range[1] >= capacity else '관찰'} | 예약 상한·현장 대기 통제 |\n"
            + "| 안전·혼잡 | 상세정보 필요 | 비상 동선과 회차별 정원 확정 |\n"
            + "| 예산 초과 | 상한 설정 | 세부 견적 승인 후 집행 |\n"
            + "| 근거 부족 | 프로그램 실적 기준으로 판단 | 방문객 수를 프로그램 수요로 대체 금지 |\n\n"
            + "## 8. 성과측정 계획\n\n"
            + "| 지표 | 측정 방법 | 목표값 |\n|---|---|---|\n"
            + "| 실제 프로그램 참여 | 회차별 입장·참여 기록 | 승인 후 설정 |\n"
            + "| 대기·정원 초과 | 회차별 대기 및 입장 제한 기록 | 승인 후 설정 |\n"
            + "| 안전사고 | 운영일지·사고보고 | 0건 |\n"
            + "| 예산 집행 | 승인 예산 대비 실제 집행 | 승인 상한 이내 |\n\n"
            + "## 9. 승인 및 변경관리\n\n"
            + "| 항목 | 기준 |\n|---|---|\n"
            + f"| 최초 승인 | {briefing['approved_by']} · {briefing['approved_at']} |\n"
            + "| 담당 조직 | 지정 필요 |\n| 변경 통제 | 예산·일정·수용인원 변경 시 재검토 |\n"
            + "| 사람의 책임 | 대외 제출, 계약, 발주, 현장 안전 최종 결정 |\n\n"
            + "### 근거 출처\n"
            + sources
            + "\n\n## 부록 A. 시각자료 운영 기준\n\n"
            + "> 아래 이미지는 실제 축제 벤치마크 사진입니다. 다만 현재 기획 대상 행사의 현장 사진은 아님을 명확히 표시하며, 컨셉·프로그램·동선 참고용으로만 사용합니다.\n\n"
            + "| 벤치마크 축제 | 참고 목적 | 출처·작가·라이선스 |\n|---|---|---|\n"
            + "| 안동 탈춤축제·하회마을 | 전통 체험·공연 구성 참고 | Wikimedia Commons · Robert · CC BY 3.0 |\n"
            + "| 진주 남강 유등축제 | 야간 조명·관람 동선 참고 | Wikimedia Commons · Asfreeas · CC BY-SA 3.0 |\n"
            + "| 서울 빛초롱축제 2014 | 도심 수변형 전시·혼잡 분산 참고 | Wikimedia Commons · travel oriented · CC BY-SA 2.0 |\n\n"
            + "사진 원본 링크와 라이선스 전문은 앱의 Third-Party Notices에서 확인할 수 있습니다.\n"
        )

    def create_plan(self, briefing_id: int) -> Dict[str, Any]:
        briefing = self.get_briefing(briefing_id)
        if briefing["status"] != "approved":
            raise ValueError("담당자 승인 전에는 기획서를 만들 수 없습니다.")
        existing = self.db.one("SELECT * FROM plans WHERE briefing_id = ?", (briefing_id,))
        if existing:
            return existing
        if missing_collection_evidence(briefing["payload"]):
            raise ValueError("수집 실패로 검토할 근거가 없어 기획서를 만들 수 없습니다.")
        now = datetime.now(KST).isoformat(timespec="seconds")
        request = briefing["payload"].get("request", {})
        title_prefix = "[시연용] " if briefing["payload"].get("data_mode") == "demo" else ""
        title = f"{title_prefix}4Sight 표준 축제기획서 · {request.get('region', '미정')} · {request.get('theme', '지역 문화 체험')}"
        content = self.render_plan_content(briefing)
        self.db.execute(
            "INSERT OR IGNORE INTO plans(briefing_id, created_at, title, content) VALUES (?, ?, ?, ?)",
            (briefing_id, now, title, content),
        )
        return self.db.one("SELECT * FROM plans WHERE briefing_id = ?", (briefing_id,))
