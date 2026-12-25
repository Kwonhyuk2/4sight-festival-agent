#!/usr/bin/env python3
"""Start 4Sight for a phone on the same trusted local network."""

import os
import secrets
import socket
import sys


def local_ip() -> str:
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("8.8.8.8", 80))
        return probe.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        probe.close()


def main() -> None:
    env = os.environ.copy()
    token = env.get("FOURSIGHT_ACCESS_TOKEN") or secrets.token_urlsafe(32)
    env["FOURSIGHT_ACCESS_TOKEN"] = token
    ip = local_ip()
    env["FOURSIGHT_ALLOWED_HOSTS"] = ",".join({ip, "localhost", "127.0.0.1", "::1"})
    print("\n4Sight 모바일 화면")
    print(f"주소: http://{ip}:8784")
    print(f"접근 토큰: {token}")
    print("Mac과 휴대폰을 같은 Wi-Fi에 연결한 뒤 위 주소를 휴대폰 브라우저에서 여세요.\n")
    args = [
        sys.executable,
        "-m",
        "foursight",
        "--host", "0.0.0.0",
        "--port", "8784",
        "--seed",
        "--schedule",
    ]
    os.execvpe(sys.executable, args, env)


if __name__ == "__main__":
    main()
