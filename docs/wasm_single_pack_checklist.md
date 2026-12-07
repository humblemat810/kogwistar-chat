# WASM Single-Pack Chat Checklist

Source requirement: the approved full-browser-stack goal. The FastHTML chat
server serves one browser application pack containing the HTMX frontend and
the Rust/WASM application worker. The browser owns the graph runtime while the
existing authenticated chat path remains available.

Every selector below is frozen before implementation. Skipped or unrun cases
are not passes.

| # | Selector | Target | Assertion |
|---|----------|--------|------------|
| CP-1.1 | `python -m pytest tests/test_wasm_single_pack.py::test_browser_page_is_a_self_contained_htmx_wasm_shell` | server | `/browser` serves the htmx 2 plus WASM shell without the legacy Pyodide bootstrap |
| CP-1.2 | `python -m pytest tests/test_wasm_single_pack.py::test_service_worker_has_root_scope` | server | `/wasm-sw.js` is served with `Service-Worker-Allowed: /` |
| CP-1.3 | `python -m pytest tests/test_wasm_single_pack.py::test_generated_pack_routes_are_explicit` | server | the worker, WASM package and PGlite vendor assets have explicit routes |
| CP-1.4 | `python -m pytest tests/test_wasm_single_pack.py::test_pack_builder_copies_the_workbench_runtime` | build | the pack builder copies the Service Worker, worker, SSE shim, WASM package and PGlite vendor assets |
| CP-1.5 | `python -m pytest tests/test_wasm_single_pack.py::test_generated_pack_is_ignored` | source | generated WASM assets do not enter git history |
| CP-1.6 | `python tests/browser_wasm_single_pack.py --browser chromium` | browser | an HTMX request is answered by the Rust/WASM worker through the Service Worker |
| CP-1.7 | same binary, the reload persistence check | browser | the PGlite projection survives a page reload |
| CP-1.8 | same binary, the native EventSource check | browser | the fragment path opens no native EventSource or fragment HTTP request |
| CP-1.9 | `python -m pytest tests/test_main_transports.py -q` | legacy | the existing chat transport and Pyodide worker contracts remain green |
| CP-1.10 | `python -m pytest tests -q` | regression | the complete non-manual chat test suite remains green |

**Baseline before implementation.** All ten cases fail because the browser
route, generated pack builder, WASM asset routes and browser proof do not
exist.

## Progress

| Slice | Frozen count | Passed | Failed | Unrun | State |
|-------|---------------|--------|--------|-------|-------|
| CP-1 | 10 | 0 | 0 | 10 | OPEN |
