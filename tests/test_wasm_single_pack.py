from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
from starlette.exceptions import HTTPException

import main


ROOT = Path(__file__).resolve().parents[1]


def _load_builder():
    path = ROOT / "scripts" / "build_wasm_workbench.py"
    spec = importlib.util.spec_from_file_location("build_wasm_workbench", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_browser_page_is_a_self_contained_htmx_wasm_shell():
    response = main.browser_page()
    page = Path(response.path).read_text(encoding="utf-8")
    relay = (ROOT / "static" / "wasm_page.js").read_text(encoding="utf-8")

    assert "/wasm-page.js" in page
    assert "/api/fragment/health" in page
    assert "htmx.org@2.0.8" in relay
    assert "htmx-ext-sse@2.2.2" in relay
    assert "static/app.js" not in page
    assert "static/worker.js" not in page


def test_service_worker_has_root_scope(tmp_path, monkeypatch):
    (tmp_path / "sw.js").write_text("self.addEventListener('fetch', () => {});", encoding="utf-8")
    monkeypatch.setattr(main, "_WASM_PACK_ROOT", tmp_path.resolve())

    response = main.wasm_service_worker()

    assert response.headers["service-worker-allowed"] == "/"
    assert response.headers["cross-origin-opener-policy"] == "same-origin"


def test_generated_pack_routes_are_explicit(tmp_path, monkeypatch):
    (tmp_path / "worker.js").write_text("self.onmessage = () => {};", encoding="utf-8")
    (tmp_path / "sse_shim.mjs").write_text("export {};", encoding="utf-8")
    package = tmp_path / "pkg"
    package.mkdir()
    (package / "module.wasm").write_bytes(b"wasm")
    vendor = tmp_path / "vendor" / "pglite"
    vendor.mkdir(parents=True)
    (vendor / "index.js").write_text("export {};", encoding="utf-8")
    monkeypatch.setattr(main, "_WASM_PACK_ROOT", tmp_path.resolve())

    assert Path(main.wasm_application_worker().path).name == "worker.js"
    assert Path(main.wasm_sse_shim().path).name == "sse_shim.mjs"
    assert Path(main.wasm_package("module.wasm").path).name == "module.wasm"
    assert Path(main.wasm_pglite_vendor("index.js").path).name == "index.js"
    with pytest.raises(HTTPException) as traversal:
        main.wasm_package("../worker.js")
    assert traversal.value.status_code == 404


def test_pack_builder_copies_the_workbench_runtime(tmp_path):
    builder = _load_builder()
    workbench = tmp_path / "workbench"
    browser = workbench / "crates" / "kogwistar-wasm-workbench" / "browser"
    browser.mkdir(parents=True)
    for name in ("sw.js", "worker.js", "sse_shim.mjs"):
        (browser / name).write_text(f"// {name}\n", encoding="utf-8")
    package = browser / "pkg"
    package.mkdir()
    (package / "module.wasm").write_bytes(b"wasm")
    pglite = workbench / "node_modules" / "@electric-sql" / "pglite" / "dist"
    pglite.mkdir(parents=True)
    (pglite / "index.js").write_text("export {};\n", encoding="utf-8")
    output = tmp_path / "pack"

    manifest = builder.assemble_pack(workbench, output, revision="test-revision")

    assert (output / "sw.js").is_file()
    assert (output / "worker.js").is_file()
    assert (output / "sse_shim.mjs").is_file()
    assert (output / "pkg" / "module.wasm").is_file()
    assert (output / "vendor" / "pglite" / "index.js").is_file()
    assert manifest["workbench_revision"] == "test-revision"
    assert json.loads((output / "manifest.json").read_text(encoding="utf-8")) == manifest


def test_generated_pack_is_ignored():
    ignored = {
        line.strip()
        for line in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }
    assert "/static/wasm/" in ignored
