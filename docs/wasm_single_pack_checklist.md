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
| CP-1.6 | `python tests/browser_wasm_single_pack.py --browser chromium` | browser | an HTMX request is answered by the Rust/WASM runtime through the Service Worker |
| CP-1.7 | same binary, the reload persistence check | browser | the PGlite projection survives a page reload |
| CP-1.8 | same binary, the native EventSource check | browser | the fragment path opens no native EventSource or fragment HTTP request |
| CP-1.9 | `python -m pytest tests/test_main_transports.py -q` | legacy | the existing chat transport and Pyodide worker contracts remain green |
| CP-1.10 | `python -m pytest tests -q` | regression | the complete non-manual chat test suite remains green |

**Baseline before implementation.** All ten cases fail because the browser
route, generated pack builder, WASM asset routes and browser proof do not
exist.

**Architecture correction.** The first browser implementation placed PGlite
inside the dedicated application worker. The real reload proof showed that the
browser can block while a new worker reopens the same IndexedDB database.
The verified graph path therefore follows the existing browser audit pattern:
the page owns PGlite and Rust/WASM, while the Service Worker routes HTMX
requests to that runtime. Dedicated workers remain available for streaming and
CPU-heavy work. No graph, event, ACL, provenance or transaction semantics are
reimplemented in JavaScript.

## Result

PASS. 10 of 10 frozen cases pass.

- CP-1.1 through CP-1.5 PASS: the browser shell, root-scope Service Worker,
  explicit asset routes, deterministic pack builder and generated-output
  exclusion are covered.
- CP-1.6 through CP-1.8 PASS in Chromium: HTMX receives the Rust fragment,
  the browser PGlite graph contains the workflow nodes, the response proves
  Service Worker transport, no native EventSource is constructed, and the same
  pack exposes the shared conversation registry and portable memory service.
- CP-1.7 PASS: the graph remains present after a literal `page.reload()`.
- CP-1.9 PASS: the legacy transport and Pyodide worker suite passes.
- CP-1.10 PASS: the complete non-manual suite reports 34 passed and 1
  deselected in the clean CI dependency set.

The stale per-frame event-row expectations were updated to the deterministic
terminal-window contract introduced by commit `489b634`. The generated OpenAPI
client remains ignored and is validated when present; a clean source checkout
must use the existing HTTP fallback.

The chat dependency set now pins the tested FastHTML 0.15 line and uses a
transparent `Div` instead of the removed `Group` helper, so the legacy four
panel layout remains compatible with current CI dependencies.

The pack pins workbench commit `0acd2c3`, which consumes the extracted Core
conversation crate and LLM-Wiki memory crate directly. Core is pinned to the
browser-safe runtime-clock merge `57d73f5`.

## Progress

| Slice | Frozen count | Passed | Failed | Unrun | State |
|-------|---------------|--------|--------|-------|-------|
| CP-1 | 10 | 10 | 0 | 0 | PASS |
