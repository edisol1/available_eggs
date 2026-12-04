"""End-to-end: start the real server process, submit over HTTP, restart, check the data is still there.

This is exactly what a reviewer does by hand, automated.
"""

import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app.py"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def start_server(port: int, db_path: Path) -> subprocess.Popen:
    env = {**os.environ, "PORT": str(port), "EGGS_DB_PATH": str(db_path), "PYTHONUNBUFFERED": "1"}
    process = subprocess.Popen(
        [sys.executable, str(APP)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=1) as response:
                if response.status == 200:
                    return process
        except OSError:
            time.sleep(0.1)
    process.kill()
    raise RuntimeError("server did not start:\n" + process.communicate()[0])


def stop_server(process: subprocess.Popen) -> str:
    process.terminate()
    return process.communicate(timeout=10)[0]


def http(method: str, url: str, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=5) as response:
        return response.status, json.loads(response.read())


def test_real_server_persists_data_across_restart_and_logs_requests(tmp_path, valid_entry):
    port, db_path = free_port(), tmp_path / "eggs.db"
    base = f"http://127.0.0.1:{port}"

    server = start_server(port, db_path)
    try:
        status, body = http("POST", f"{base}/submit", valid_entry)
        assert status == 201
    finally:
        first_logs = stop_server(server)

    assert f"POST /submit 201" in first_logs  # console log has method, path, status
    assert "GET /healthz 200" in first_logs

    server = start_server(port, db_path)  # restart: new process, same database file
    try:
        status, entries = http("GET", f"{base}/entries")
    finally:
        stop_server(server)

    assert status == 200
    assert [entry["id"] for entry in entries] == [body["id"]]
