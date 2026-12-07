# Browser/WASM, SSE and code runner walkthrough

This walkthrough shows the two complementary browser demos in this repo:

- `/browser` proves the Rust/WASM + browser PGlite stack.
- `/` proves the HTMX SSE delivery path and the Pyodide code runner.

The screenshots use the deterministic fake backend, so they do not call an LLM.

## Quick start

```powershell
# From kogwistar-chat
$env:GRAPHRAG_SERVER_URL = "http://127.0.0.1:28111"
$env:CHAT_STREAM_MODE = "sse"

# Build the deterministic WASM pack from the sibling workbench checkout.
.venv\Scripts\python.exe scripts\build_wasm_workbench.py `
  --workbench-repo ..\kogwistar-wasm-workbench `
  --output static\wasm

# Start the deterministic backend.
.venv\Scripts\python.exe tests\fake_core_server.py --port 28111

# In a second shell, start the chat app.
.venv\Scripts\python.exe main.py
```

Then open:

- `http://127.0.0.1:5173/browser`
- `http://127.0.0.1:5173/`

## Step-by-step proof

### 1. Open the chat login page

Use **Dev Login (RW Access)** when you want to avoid a real OIDC flow.

<img src="https://raw.githubusercontent.com/humblemat810/kogwistar-chat/main/docs/images/01_login.png" width="720" alt="Login page">

### 2. Enter the four-panel chat UI

The fake backend supplies the deterministic conversation and completed run. This
is the host page for the SSE and Pyodide demos.

<img src="https://raw.githubusercontent.com/humblemat810/kogwistar-chat/main/docs/images/02_home.png" width="720" alt="Four-panel chat UI">

At narrower browser widths, the four panels reflow into a two-column layout so
the conversation and its controls remain readable without horizontal scrolling.

<img src="https://raw.githubusercontent.com/humblemat810/kogwistar-chat/main/docs/images/06_ui_responsive.png" width="720" alt="Responsive two-column chat UI at 1100px">

### 3. Send a synthetic `code.run` SSE event

Click **Mock SSE Event**. This dispatches the same rendered SSE code-delivery
path that the browser uses for real `code.run` messages:

- the event appears in **Agent Events**,
- the code block is rendered,
- the **Run in Browser** button is attached,
- the code is also placed in **Script Queue**.

<img src="https://raw.githubusercontent.com/humblemat810/kogwistar-chat/main/docs/images/03_sse_code_delivery.png" width="720" alt="SSE-rendered code block and queued script">

### 4. Run the queued script in the browser

Select the queued script and click **Approve Selected**. The browser sends it to
the separate Pyodide worker and waits for the worker result. The queue item
changes to **Completed** when the worker returns.

<img src="https://raw.githubusercontent.com/humblemat810/kogwistar-chat/main/docs/images/04_code_runner_result.png" width="720" alt="Pyodide worker result">

### 5. Open the Rust/WASM browser stack

Navigate to `/browser`. The status line should show:

- `Rust/WASM browser runtime ready`
- `the wasm fragment router is serving the browser`
- the browser PGlite graph contains `start` and `finish`.

<img src="https://raw.githubusercontent.com/humblemat810/kogwistar-chat/main/docs/images/05_wasm_browser_stack.png" width="720" alt="Rust/WASM browser stack">

## What is proven

| Capability | Evidence |
| --- | --- |
| HTMX/SSE-rendered code | `code.run` event appears and queues the script |
| Browser code execution | Pyodide worker returns a completed result |
| Rust/WASM runtime | `/browser` reports the fragment router is serving |
| Browser PGlite graph | `/browser` shows `start` and `finish` after load |

## Scope

The current Pyodide code runner lives on the `/` chat page, not inside the
`/browser` Rust/WASM page. The two demos are complementary:

- `/` proves HTML/SSE code delivery and Python execution in the browser.
- `/browser` proves the shared Rust/WASM fragment and browser-owned PGlite path.


