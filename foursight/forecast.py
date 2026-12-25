from math import ceil, floor
from typing import Any, Dict, List


def usable_program_analogs(analogs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Return only records with actual program-attendance evidence."""
    return [row for row in analogs if row.get("program_attendance") is not None]


class DemandForecaster:
    """Transparent analog forecast; it never converts total visitors into program demand."""

    def predict(self, event: Dict[str, Any], analogs: List[Dict[str, Any]]) -> Dict[str, Any]:
        capacity = int(event["capacity_per_session"]) * int(event["sessions"])
        usable = usable_program_analogs(analogs)
        if not usable:
            return {
                "status": "insufficient_data",
                "range": None,
                "capacity": capacity,
                "reason": "비교 가능한 프로그램별 실제 참여 기록이 없어 수치 추정을 보류합니다.",
                "sources": [row.get("source", "출처 미상") for row in analogs],
            }

        target = event.get("target_audience")
        weighted_total = 0.0
        weight_total = 0.0
        for row in usable:
            weight = 1.0 if row.get("target_audience") == target else 0.7
            weighted_total += float(row["program_attendance"]) * weight
            weight_total += weight
        estimate = weighted_total / weight_total
        low = max(0, floor(estimate * 0.85))
        high = min(capacity, ceil(estimate * 1.15))
        low = min(low, high)
        return {
            "status": "estimated",
            "range": [low, high],
            "point": min(capacity, round(estimate)),
            "capacity": capacity,
            "reason": "프로그램별 실제 참여 기록의 가중 평균을 사용하고 승인 정원으로 상한을 제한했습니다.",
            "sources": [row.get("source", "출처 미상") for row in usable],
        }
