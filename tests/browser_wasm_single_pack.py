"""Real-browser proof for the chat server's Rust/WASM single pack."""

from __future__ import annotations

import argparse
import os
import random
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]


def _free_port() -> int:
    for _ in range(100):
        candidate = random.randint(20000, 50000)
        with socket.socket() as listener:
            try:
                listener.bind(("127.0.0.1", candidate))
            except OSError:
                continue
            return candidate
    raise RuntimeError("could not allocate a browser-safe server port")


def _chromium_path() -> str | None:
    override = os.getenv("PLAYWRIGHT_CHROMIUM_PATH")
    if override:
        return override
    local_app_data = Path(os.getenv("LOCALAPPDATA", ""))
    candidates = sorted(
        local_app_data.glob("ms-playwright/chromium-*/chrome-win64/chrome.exe"),
        reverse=True,
    )
    return str(candidates[0]) if candidates else None


def _wait_for_server(url: str, process: subprocess.Popen[bytes]) -> None:
    deadline = time.time() + 60
    while time.time() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"chat server exited with {process.returncode}")
        try:
            if httpx.get(url, timeout=1).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.2)
    raise RuntimeError("chat server did not become ready")


def run(browser_name: str) -> None:
    port = _free_port()
    database_name = f"chat-browser-{uuid.uuid4().hex}"
    base_url = f"http://127.0.0.1:{port}"
    environment = {
        **os.environ,
        "CHAT_APP_PORT": str(port),
        "CHAT_RELOAD": "false",
        "CHAT_STREAM_MODE": "poll",
        "GRAPHRAG_SERVER_URL": "http://127.0.0.1:1",
        "PYTHONUNBUFFERED": "1",
    }
    process = subprocess.Popen(
        [sys.executable, "main.py"],
        cwd=ROOT,
        env=environment,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )
    failures: list[str] = []

    def check(name: str, condition: bool, detail: str = "") -> None:
        passed = bool(condition)
        print(f"{'PASS' if passed else 'FAIL'}  {name}{f' -> {detail}' if detail else ''}")
        if not passed:
            failures.append(name)

    try:
        _wait_for_server(f"{base_url}/browser", process)
        with sync_playwright() as playwright:
            launcher = getattr(playwright, browser_name)
            launch_options = {}
            executable = _chromium_path() if browser_name == "chromium" else None
            if executable:
                launch_options["executable_path"] = executable
            browser = launcher.launch(headless=True, **launch_options)
            context = browser.new_context()
            page = context.new_page()
            page_errors: list[str] = []
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            page.on(
                "console",
                lambda message: print(f"BROWSER CONSOLE {message.type}: {message.text}"),
            )
            url = f"{base_url}/browser?db={database_name}"
            page.goto(url, wait_until="load")
            try:
                page.wait_for_function("window.__WASM_CHAT_READY__ === true", timeout=60000)
            except Exception:
                print("browser status:", page.text_content("#browser-status"))
                print("browser trace:", page.evaluate("window.__WASM_CHAT_TRACE__"))
                print("page errors:", page_errors)
                raise
            page.wait_for_selector("#health .fragment-health", timeout=120000)
            page.wait_for_selector("#summary .fragment-graph-summary", timeout=120000)

            summary = page.text_content("#summary") or ""
            trace = page.evaluate("window.__WASM_CHAT_TRACE__")
            native_event_source_calls = page.evaluate(
                "window.__NATIVE_EVENT_SOURCE_CALLS__"
            )
            check(
                "the Rust/WASM runtime answers the HTMX fragment",
                "wasm fragment router" in (page.text_content("#health") or ""),
                page.text_content("#health") or "",
            )
            check(
                "the browser PGlite graph contains the workflow nodes",
                "start" in summary and "finish" in summary,
                summary.strip(),
            )
            check(
                "the fragment response proves Service Worker transport",
                any(
                    entry.get("transport") == "service-worker"
                    for entry in trace
                    if isinstance(entry, dict)
                ),
                str(trace),
            )
            check(
                "no native EventSource is constructed",
                native_event_source_calls == 0,
                str(native_event_source_calls),
            )
            service_results = page.evaluate("window.__CHAT_BROWSER_SERVICES__")
            check(
                "the single pack exposes the shared conversation registry",
                any(
                    operation == "aa_prepare" and version == "v1"
                    for operation, version in service_results.get("conversationOperations", [])
                ),
                str(service_results.get("conversationOperations")),
            )
            check(
                "the single pack captures and recalls portable memory",
                service_results.get("memoryCapture", {}).get("status") == "captured"
                and service_results.get("memoryRecall", {}).get("count") == 1,
                str(service_results.get("memoryRecall")),
            )

            page.evaluate("window.__CLOSE_WASM_DATABASE__()")
            page.reload(wait_until="load")
            try:
                page.wait_for_function("window.__WASM_CHAT_READY__ === true", timeout=60000)
            except Exception:
                print("reload status:", page.text_content("#browser-status"))
                print("reload trace:", page.evaluate("window.__WASM_CHAT_TRACE__"))
                print(
                    "reload controller:",
                    page.evaluate("Boolean(navigator.serviceWorker && navigator.serviceWorker.controller)"),
                )
                raise
            try:
                page.wait_for_selector("#summary .fragment-graph-summary", timeout=120000)
            except Exception:
                print("reloaded summary:", page.inner_html("#summary"))
                print("reloaded trace:", page.evaluate("window.__WASM_CHAT_TRACE__"))
                print("reloaded page errors:", page_errors)
                raise
            reloaded_summary = page.text_content("#summary") or ""
            check(
                "the PGlite projection survives reload",
                "start" in reloaded_summary and "finish" in reloaded_summary,
                reloaded_summary.strip(),
            )
            check("the browser page has no uncaught error", not page_errors, " | ".join(page_errors))
            context.close()
            browser.close()
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()

    if failures:
        raise SystemExit(f"{len(failures)} browser check(s) failed: {', '.join(failures)}")
    print("all chat single-pack browser checks passed")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser", default="chromium")
    args = parser.parse_args()
    run(args.browser)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
