from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
import requests

if os.getenv("RUN_BROWSER_SMOKE") != "1":
    pytest.skip("Set RUN_BROWSER_SMOKE=1 to run browser smoke tests.", allow_module_level=True)

playwright_sync_api = pytest.importorskip("playwright.sync_api")
sync_playwright = playwright_sync_api.sync_playwright

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIR = PROJECT_ROOT / "frontend"


def _find_free_port() -> int:
    with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        return int(sock.getsockname()[1])


def _wait_http_ready(url: str, timeout_seconds: float = 20.0) -> None:
    deadline = time.time() + timeout_seconds
    last_error = ""
    while time.time() < deadline:
        try:
            response = requests.get(url, timeout=1.0)
            if response.status_code < 500:
                return
            last_error = f"status={response.status_code}"
        except requests.RequestException as exc:
            last_error = str(exc)
        time.sleep(0.2)
    raise RuntimeError(f"Service not ready at {url}; last_error={last_error}")


def _start_process(args: list[str], cwd: Path, env: dict[str, str]) -> subprocess.Popen[str]:
    return subprocess.Popen(
        args,
        cwd=str(cwd),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


def _stop_process(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=8)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)


def _wait_for_mode_output_json(page: Any, expected_mode: str, timeout_seconds: float = 20.0) -> dict[str, Any]:
    deadline = time.time() + timeout_seconds
    last_output = ""

    while time.time() < deadline:
        output_text = page.locator("#output").inner_text().strip()
        last_output = output_text
        if output_text and "failed" not in output_text.lower():
            try:
                payload = json.loads(output_text)
            except json.JSONDecodeError:
                pass
            else:
                if payload.get("mode") == expected_mode:
                    return payload
        page.wait_for_timeout(250)

    raise AssertionError(f"Expected output mode '{expected_mode}' but got: {last_output}")


def test_frontend_browser_click_flow() -> None:
    api_port = _find_free_port()
    frontend_port = _find_free_port()

    api_env = os.environ.copy()
    src_path = str(PROJECT_ROOT / "src")
    existing_pythonpath = api_env.get("PYTHONPATH", "")
    api_env["PYTHONPATH"] = src_path if not existing_pythonpath else f"{src_path}{os.pathsep}{existing_pythonpath}"

    api_proc = _start_process(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "world_twin.api.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(api_port),
            "--log-level",
            "warning",
        ],
        cwd=PROJECT_ROOT,
        env=api_env,
    )

    frontend_proc = _start_process(
        [
            sys.executable,
            "-m",
            "http.server",
            str(frontend_port),
            "--bind",
            "127.0.0.1",
        ],
        cwd=FRONTEND_DIR,
        env=os.environ.copy(),
    )

    try:
        _wait_http_ready(f"http://127.0.0.1:{api_port}/health")
        _wait_http_ready(f"http://127.0.0.1:{frontend_port}/index.html")

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(
                f"http://127.0.0.1:{frontend_port}/index.html?apiRoot=http://127.0.0.1:{api_port}",
                wait_until="domcontentloaded",
                timeout=20000,
            )

            page.locator("#runTimelineBtn").dispatch_event("click")
            timeline_payload = _wait_for_mode_output_json(page, "timeline")
            assert timeline_payload["steps"] >= 1
            assert "final" in timeline_payload

            page.locator("#runCompareBtn").dispatch_event("click")
            compare_payload = _wait_for_mode_output_json(page, "diff")
            assert "recommendation" in compare_payload
            assert "score_delta" in compare_payload

            page.locator("#runDataGapBtn").dispatch_event("click")
            data_gap_payload = _wait_for_mode_output_json(page, "data-gaps")
            assert "uncertainty_score" in data_gap_payload
            assert isinstance(data_gap_payload["uncertainty_score"], (int, float))

            page.wait_for_timeout(500)
            assert page.locator("#gapCards .card").count() >= 1
            browser.close()
    finally:
        _stop_process(frontend_proc)
        _stop_process(api_proc)
