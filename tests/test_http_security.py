import http.client
import json
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path

from foursight.app import BoundedThreadingHTTPServer, Runtime, build_handler, validate_bind_security


class HttpSecurityTest(unittest.TestCase):
    def test_non_loopback_bind_requires_strong_token(self):
        validate_bind_security("127.0.0.1", None)
        with self.assertRaises(ValueError):
            validate_bind_security("0.0.0.0", None)
        with self.assertRaises(ValueError):
            validate_bind_security("0.0.0.0", "short")
        with self.assertRaises(ValueError):
            validate_bind_security("0.0.0.0", "0123456789abcdef")
        validate_bind_security("0.0.0.0", "0123456789abcdef", {"192.168.1.10"})

    def test_post_requires_json_token_same_origin_and_bounded_body(self):
        with tempfile.TemporaryDirectory() as tempdir:
            runtime = Runtime(Path(tempdir) / "test.db")
            server = BoundedThreadingHTTPServer(
                ("127.0.0.1", 0),
                build_handler(runtime, access_token="0123456789abcdef", max_body_bytes=256),
                max_workers=2,
            )
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            host, port = server.server_address

            def post(body, headers):
                connection = http.client.HTTPConnection(host, port, timeout=2)
                connection.request("POST", "/api/chat", body=body, headers=headers)
                response = connection.getresponse()
                payload = response.read()
                connection.close()
                return response.status, payload

            try:
                status, _ = post("{}", {"Content-Type": "text/plain"})
                self.assertEqual(status, 415)
                status, _ = post("{}", {"Content-Type": "application/json"})
                self.assertEqual(status, 401)
                status, _ = post("{}", {
                    "Content-Type": "application/json",
                    "Authorization": "Bearer 0123456789abcdef",
                    "Origin": "https://evil.example",
                    "Host": f"{host}:{port}",
                })
                self.assertEqual(status, 403)
                status, _ = post("x" * 257, {
                    "Content-Type": "application/json",
                    "Authorization": "Bearer 0123456789abcdef",
                })
                self.assertEqual(status, 413)
                status, payload = post(json.dumps({"message": "오늘 아침 브리핑 보여줘"}), {
                    "Content-Type": "application/json",
                    "Authorization": "Bearer 0123456789abcdef",
                    "Origin": f"http://{host}:{port}",
                    "Host": f"{host}:{port}",
                })
                self.assertEqual(status, 200)
                self.assertIn(b"empty", payload)
            finally:
                server.shutdown()
                server.server_close()
                runtime.database.close()
                worker.join(2)

    def test_state_get_requires_token_but_health_stays_public(self):
        with tempfile.TemporaryDirectory() as tempdir:
            runtime = Runtime(Path(tempdir) / "test.db")
            server = BoundedThreadingHTTPServer(
                ("127.0.0.1", 0), build_handler(runtime, access_token="0123456789abcdef")
            )
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            host, port = server.server_address
            try:
                connection = http.client.HTTPConnection(host, port, timeout=2)
                connection.request("GET", "/api/state")
                response = connection.getresponse()
                response.read()
                self.assertEqual(response.status, 401)
                connection.close()

                connection = http.client.HTTPConnection(host, port, timeout=2)
                connection.request("GET", "/api/health")
                response = connection.getresponse()
                response.read()
                self.assertEqual(response.status, 200)
                connection.close()

                connection = http.client.HTTPConnection(host, port, timeout=2)
                connection.request("GET", "/api/state", headers={"Authorization": "Bearer 0123456789abcdef"})
                response = connection.getresponse()
                response.read()
                self.assertEqual(response.status, 200)
                connection.close()
            finally:
                server.shutdown()
                server.server_close()
                runtime.database.close()
                worker.join(2)

    def test_incomplete_client_is_disconnected_after_read_timeout(self):
        with tempfile.TemporaryDirectory() as tempdir:
            runtime = Runtime(Path(tempdir) / "test.db")
            server = BoundedThreadingHTTPServer(
                ("127.0.0.1", 0), build_handler(runtime), max_workers=1, request_timeout=0.05
            )
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                client = socket.create_connection(server.server_address, timeout=1)
                client.settimeout(1)
                client.sendall(b"GET /api/state HTTP/1.1\r\nHost: localhost\r\n")
                self.assertEqual(client.recv(1), b"")
                client.close()
            finally:
                server.shutdown()
                server.server_close()
                runtime.database.close()
                worker.join(2)

    def test_tokenless_loopback_rejects_dns_rebinding_host(self):
        with tempfile.TemporaryDirectory() as tempdir:
            runtime = Runtime(Path(tempdir) / "test.db")
            server = BoundedThreadingHTTPServer(("127.0.0.1", 0), build_handler(runtime))
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            host, port = server.server_address
            try:
                connection = http.client.HTTPConnection(host, port, timeout=2)
                connection.request(
                    "POST",
                    "/api/chat",
                    body=json.dumps({"message": "오늘 아침 브리핑 보여줘"}),
                    headers={
                        "Content-Type": "application/json",
                        "Host": f"attacker.example:{port}",
                        "Origin": f"http://attacker.example:{port}",
                    },
                )
                response = connection.getresponse()
                response.read()
                self.assertEqual(response.status, 403)
                connection.close()
            finally:
                server.shutdown()
                server.server_close()
                runtime.database.close()
                worker.join(2)

    def test_token_does_not_allow_an_attacker_controlled_host_for_html_or_api(self):
        with tempfile.TemporaryDirectory() as tempdir:
            runtime = Runtime(Path(tempdir) / "test.db")
            server = BoundedThreadingHTTPServer(
                ("127.0.0.1", 0),
                build_handler(runtime, access_token="0123456789abcdef"),
            )
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            host, port = server.server_address
            try:
                connection = http.client.HTTPConnection(host, port, timeout=2)
                connection.request("GET", "/", headers={"Host": "evil.example"})
                response = connection.getresponse()
                response.read()
                self.assertEqual(response.status, 403)
                connection.close()

                connection = http.client.HTTPConnection(host, port, timeout=2)
                connection.request(
                    "POST",
                    "/api/chat",
                    body=b'{"message":"test"}',
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": "Bearer 0123456789abcdef",
                        "Origin": "http://evil.example",
                        "Host": "evil.example",
                    },
                )
                response = connection.getresponse()
                response.read()
                self.assertEqual(response.status, 403)
                connection.close()
            finally:
                server.shutdown()
                server.server_close()
                runtime.database.close()
                worker.join(2)

    def test_trickling_client_cannot_hold_only_worker_past_absolute_deadline(self):
        with tempfile.TemporaryDirectory() as tempdir:
            runtime = Runtime(Path(tempdir) / "test.db")
            server = BoundedThreadingHTTPServer(
                ("127.0.0.1", 0),
                build_handler(runtime),
                max_workers=1,
                request_timeout=0.05,
                request_deadline=0.15,
            )
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            stop = threading.Event()
            client = socket.create_connection(server.server_address, timeout=1)

            def trickle():
                while not stop.is_set():
                    try:
                        client.sendall(b"G")
                    except OSError:
                        break
                    time.sleep(0.02)

            sender = threading.Thread(target=trickle, daemon=True)
            sender.start()
            try:
                time.sleep(0.25)
                connection = http.client.HTTPConnection(*server.server_address, timeout=1)
                connection.request("GET", "/api/health")
                response = connection.getresponse()
                response.read()
                self.assertEqual(response.status, 200)
                connection.close()
            finally:
                stop.set()
                client.close()
                sender.join(1)
                server.shutdown()
                server.server_close()
                runtime.database.close()
                worker.join(2)


if __name__ == "__main__":
    unittest.main()
