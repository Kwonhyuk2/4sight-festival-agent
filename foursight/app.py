import argparse
import hmac
import ipaddress
import json
import os
import socket
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Iterable, Optional
from urllib.parse import urlparse

from .collectors import FestivalCollector, NewsCollector
from .database import Database
from .morning import run_morning_briefing
from .orchestrator import ConversationOrchestrator
from .paths import default_input_path, get_data_dir, package_root, web_index_path
from .scheduler import DailyScheduler
from .service import FestivalAgentService

RUNTIME_DATA = get_data_dir() / "data"


def _is_loopback_host(host: str) -> bool:
    value = host.strip("[]").rstrip(".").lower()
    if value == "localhost":
        return True
    try:
        return ipaddress.ip_address(value).is_loopback
    except ValueError:
        return False


def validate_bind_security(
    host: str,
    access_token: Optional[str] = None,
    allowed_hosts: Optional[Iterable[str]] = None,
) -> None:
    if not _is_loopback_host(host) and (not access_token or len(access_token) < 16):
        raise ValueError("Non-loopback binding requires FOURSIGHT_ACCESS_TOKEN with at least 16 characters.")
    if not _is_loopback_host(host) and not allowed_hosts:
        raise ValueError("Non-loopback binding requires an explicit FOURSIGHT_ALLOWED_HOSTS list.")


class BoundedThreadingHTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(
        self,
        server_address,
        handler_class,
        max_workers: int = 32,
        request_timeout: float = 10.0,
        request_deadline: float = 120.0,
    ):
        self._request_slots = threading.BoundedSemaphore(max_workers)
        self.request_timeout = request_timeout
        self.request_deadline = request_deadline
        super().__init__(server_address, handler_class)

    def get_request(self):
        request, client_address = super().get_request()
        request.settimeout(self.request_timeout)
        return request, client_address

    def process_request(self, request, client_address):
        self._request_slots.acquire()
        try:
            super().process_request(request, client_address)
        except Exception:
            self._request_slots.release()
            raise

    def process_request_thread(self, request, client_address):
        def expire_request():
            try:
                request.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

        deadline = threading.Timer(self.request_deadline, expire_request)
        deadline.daemon = True
        deadline.start()
        try:
            super().process_request_thread(request, client_address)
        finally:
            deadline.cancel()
            self._request_slots.release()

    def handle_error(self, request, client_address):
        error = sys.exc_info()[1]
        if isinstance(error, (BrokenPipeError, ConnectionResetError)):
            return
        super().handle_error(request, client_address)


class AppController:
    def __init__(self, service: FestivalAgentService):
        self.service = service
        self.orchestrator = ConversationOrchestrator(service)

    def state(self) -> Dict[str, Any]:
        return {
            "company": "4Sight",
            "briefings": self.service.list_briefings(),
            "plans": self.service.list_plans(),
        }

    def chat(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self.orchestrator.handle(str(payload.get("message", "")))

    def approve(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self.service.approve_briefing(int(payload["briefing_id"]), payload.get("approved_by", "행사기획 담당자"))

    def plan(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self.service.create_plan(int(payload["briefing_id"]))


class Runtime:
    def __init__(self, database_path: Path):
        self.database = Database(database_path)
        self.service = FestivalAgentService(self.database)
        self.controller = AppController(self.service)
        self.default_input = json.loads(default_input_path().read_text(encoding="utf-8"))

    def ensure_verified_snapshot(self):
        path = package_root() / "resources" / "data" / "verified_snapshot.json"
        if path.is_file():
            snapshot = json.loads(path.read_text(encoding="utf-8"))
            return self.service.create_briefing(
                news=snapshot["news"], festivals=snapshot["festivals"],
                request=snapshot["request"], verified_at=snapshot["verified_at"],
            )
        return self.service.latest_briefing()

    def build_morning_request(self, event_conditions: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        request = {"theme": "지역 문화 체험", "target_audience": "미정", "capacity_per_session": 0, "sessions": 0}
        conditions = event_conditions or {}
        purpose = str(conditions.get("event_purpose") or "").strip()
        participant_min = conditions.get("participant_min")
        participant_max = conditions.get("participant_max")
        budget_min = conditions.get("budget_min")
        budget_max = conditions.get("budget_max")
        event_start = str(conditions.get("event_start") or "").strip()
        event_end = str(conditions.get("event_end") or "").strip()
        if purpose:
            request["event_purpose"] = purpose
            request["theme"] = purpose
        participant_values = sorted(int(value) for value in (participant_min, participant_max) if value)
        if participant_values:
            request["participant_min"] = participant_values[0]
            request["participant_max"] = participant_values[-1]
            request["capacity_per_session"] = participant_values[-1]
            request["sessions"] = 1
        budget_values = sorted(int(value) for value in (budget_min, budget_max) if value)
        if budget_values:
            request["budget_min"] = budget_values[0]
            request["budget_max"] = budget_values[-1]
            request["budget"] = budget_values[-1]
        if event_start:
            request["event_start"] = event_start
        if event_end:
            request["event_end"] = event_end
        if event_start or event_end:
            request["event_period"] = f"{event_start or '미정'} ~ {event_end or '미정'}"
        return request

    def run_morning(self, event_conditions: Optional[Dict[str, Any]] = None):
        request = self.build_morning_request(event_conditions)
        return run_morning_briefing(
            self.service,
            NewsCollector(),
            [],
            request,
            [],
            festival_collector=FestivalCollector(),
        )


def build_handler(
    runtime: Runtime,
    access_token: Optional[str] = None,
    max_body_bytes: int = 1_000_000,
    allowed_hosts: Optional[Iterable[str]] = None,
):
    normalized_allowed_hosts = {
        str(host).strip().strip("[]").rstrip(".").lower()
        for host in (allowed_hosts if allowed_hosts is not None else {"localhost", "127.0.0.1", "::1"})
        if str(host).strip()
    }

    class Handler(BaseHTTPRequestHandler):
        def _json(self, status: int, payload: Any):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _authorize_host(self) -> bool:
            raw_host = self.headers.get("Host", "")
            try:
                hostname = urlparse(f"//{raw_host}").hostname
            except ValueError:
                hostname = None
            normalized = hostname.strip("[]").rstrip(".").lower() if hostname else ""
            if not normalized or normalized not in normalized_allowed_hosts:
                self._json(403, {"error": "invalid_host"})
                return False
            return True

        def _authorize_token(self) -> bool:
            if not access_token:
                return True
            provided = self.headers.get("Authorization", "")
            expected = f"Bearer {access_token}"
            if not hmac.compare_digest(provided, expected):
                self._json(401, {"error": "unauthorized"})
                return False
            return True

        def _authorize_post(self) -> bool:
            if not self._authorize_host():
                return False
            content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            if content_type != "application/json":
                self._json(415, {"error": "unsupported_media_type", "message": "Content-Type must be application/json"})
                return False
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._json(400, {"error": "invalid_content_length"})
                return False
            if length < 0 or length > max_body_bytes:
                self._json(413, {"error": "payload_too_large"})
                return False
            if not self._authorize_token():
                return False
            origin = self.headers.get("Origin")
            if origin:
                origin_host = urlparse(origin).netloc.lower()
                request_host = self.headers.get("Host", "").lower()
                if origin_host != request_host:
                    self._json(403, {"error": "cross_origin_forbidden"})
                    return False
            return True

        def _body(self):
            length = int(self.headers.get("Content-Length", "0"))
            return json.loads(self.rfile.read(length).decode("utf-8") or "{}")

        def do_GET(self):
            path = urlparse(self.path).path
            if not self._authorize_host():
                return
            if path.startswith("/api/") and path != "/api/health":
                if not self._authorize_token():
                    return
            if path == "/api/state":
                return self._json(200, runtime.controller.state())
            if path == "/api/health":
                return self._json(200, {"ok": True, "service": "4Sight"})
            if path in ("/", "/index.html"):
                content = web_index_path().read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
                return
            self._json(404, {"error": "not_found"})

        def do_POST(self):
            if not self._authorize_post():
                return
            path = urlparse(self.path).path
            try:
                payload = self._body()
                if path == "/api/chat":
                    result = runtime.controller.chat(payload)
                elif path == "/api/briefings/approve":
                    result = runtime.controller.approve(payload)
                elif path == "/api/plans/create":
                    result = runtime.controller.plan(payload)
                elif path == "/api/briefings/run":
                    result = runtime.run_morning()
                else:
                    return self._json(404, {"error": "not_found"})
                self._json(200, result)
            except Exception as error:
                self._json(400, {"error": type(error).__name__, "message": str(error)})

        def log_message(self, format, *args):
            print(f"4Sight HTTP · {format % args}")

    return Handler


def main():
    parser = argparse.ArgumentParser(description="4Sight regional festival agent")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8784)
    parser.add_argument("--database", type=Path, default=RUNTIME_DATA / "foursight.db")
    parser.add_argument("--seed", action="store_true", help="Create a live morning briefing when the database is empty")
    parser.add_argument("--open", action="store_true", help="Open the app in the default browser")
    parser.add_argument("--schedule", action="store_true", help="Run the morning briefing every day while the app is running")
    parser.add_argument("--morning-hour", type=int, default=8)
    args = parser.parse_args()
    access_token = os.environ.get("FOURSIGHT_ACCESS_TOKEN")
    allowed_hosts = {
        item.strip()
        for item in os.environ.get("FOURSIGHT_ALLOWED_HOSTS", "").split(",")
        if item.strip()
    }
    if _is_loopback_host(args.host):
        allowed_hosts.update({"localhost", "127.0.0.1", "::1", args.host})
    validate_bind_security(args.host, access_token, allowed_hosts)

    runtime = Runtime(args.database)
    if args.seed and not runtime.service.latest_briefing():
        try:
            briefing = runtime.run_morning()
            print(f"Created briefing #{briefing['id']} with {len(briefing['payload']['news'])} news items")
        except Exception as error:
            print(f"Live news collection failed: {error}")
    runtime.ensure_verified_snapshot()
    server = BoundedThreadingHTTPServer(
        (args.host, args.port),
        build_handler(runtime, access_token=access_token, allowed_hosts=allowed_hosts),
    )
    url = f"http://{args.host}:{args.port}"
    scheduler = DailyScheduler(runtime.run_morning, hour=args.morning_hour) if args.schedule else None
    if scheduler:
        scheduler.start()
        print(f"Daily morning briefing scheduled for {args.morning_hour:02d}:00 local time")
    if args.open:
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    print(f"4Sight is running at {url}")
    try:
        server.serve_forever()
    finally:
        if scheduler:
            scheduler.stop()
        runtime.database.close()


if __name__ == "__main__":
    main()
