const params = new URLSearchParams(location.search);
const databaseName = params.get("db") || "kogwistar-chat-browser";
const seedKey = `kogwistar-wasm-seeded:${databaseName}`;
let workloadSeeded = localStorage.getItem(seedKey) === "true";
const trace = [];
window.__WASM_CHAT_TRACE__ = trace;
window.__NATIVE_EVENT_SOURCE_CALLS__ = 0;

const statusElement = document.getElementById("browser-status");

document.body.addEventListener("htmx:afterRequest", (event) => {
    trace.push({
        type: "after-request",
        transport: event.detail?.xhr?.getResponseHeader("X-Kogwistar-Transport") || "",
    });
});
document.body.addEventListener("htmx:beforeRequest", (event) => {
    trace.push({
        type: "before-request",
        path: event.detail?.requestConfig?.path || "",
    });
});

function loadScript(source) {
    return new Promise((resolve, reject) => {
        const script = document.createElement("script");
        script.src = source;
        script.onload = resolve;
        script.onerror = () => reject(new Error(`script failed: ${source}`));
        document.head.appendChild(script);
    });
}

async function claimServiceWorker() {
    if (!("serviceWorker" in navigator)) {
        throw new Error("no Service Worker support");
    }
    if (!navigator.serviceWorker.controller) {
        await navigator.serviceWorker.register(
            `/wasm-sw.js?db=${encodeURIComponent(databaseName)}`,
            { scope: "/" },
        );
        await navigator.serviceWorker.ready;
    }
    for (let attempt = 0; attempt < 200; attempt += 1) {
        if (navigator.serviceWorker.controller) {
            return;
        }
        await new Promise((resolve) => setTimeout(resolve, 50));
    }
    throw new Error("the Service Worker did not control the page");
}

async function boot() {
    await claimServiceWorker();
    trace.push({ type: "stage", stage: "service-worker-claimed" });

    const { PGlite } = await import("/vendor/pglite/index.js");
    const wasm = await import("/pkg/kogwistar_wasm_workbench.js");
    await wasm.default("/pkg/kogwistar_wasm_workbench_bg.wasm");
    const database = await PGlite.create(`idb://${databaseName}`);
    const conversationOperations = JSON.parse(await wasm.conversation_operations_json());
    const memoryCapture = JSON.parse(await wasm.capture_memory_json(JSON.stringify([{
        workspace_id: "chat-browser",
        statement: "chat browser memory",
        rationale: "portable memory crate in the single pack",
        kind: "decision",
        confidence: "verified",
    }])));
    const memoryRecall = JSON.parse(await wasm.recall_memory_json(
        "chat-browser",
        "memory",
        true,
        null,
    ));
    window.__CHAT_BROWSER_SERVICES__ = {
        conversationOperations,
        memoryCapture,
        memoryRecall,
    };
    wasm.bind_database(database);
    window.__CLOSE_WASM_DATABASE__ = () => database.close();
    trace.push({ type: "stage", stage: "wasm-pglite-ready" });

    navigator.serviceWorker.addEventListener("message", async (event) => {
        const message = event.data;
        if (!message || message.type !== "fragment" || !event.ports[0]) {
            return;
        }
        try {
            const raw = await wasm.dispatch_fragment(JSON.stringify(message.request));
            event.ports[0].postMessage({ ok: true, response: JSON.parse(raw) });
        } catch (error) {
            event.ports[0].postMessage({
                ok: false,
                error: String(error && error.stack ? error.stack : error),
            });
        }
    });

    if (!workloadSeeded) {
        await wasm.run_workflow_graph_workload("pglite_proof");
        workloadSeeded = true;
        localStorage.setItem(seedKey, "true");
        trace.push({ type: "workload-seeded" });
    }

    await loadScript("https://unpkg.com/htmx.org@2.0.8");
    trace.push({ type: "stage", stage: "htmx-loaded" });
    const NativeEventSource = window.EventSource;
    if (typeof NativeEventSource === "function") {
        window.EventSource = new Proxy(NativeEventSource, {
            construct(target, args) {
                window.__NATIVE_EVENT_SOURCE_CALLS__ += 1;
                return Reflect.construct(target, args);
            },
        });
    }
    const streamWorker = new Worker("/wasm-worker.js", { type: "module" });
    const { installWorkerEventSource } = await import("/wasm-sse-shim.mjs");
    trace.push({ type: "stage", stage: "sse-shim-loaded" });
    installWorkerEventSource(htmx, streamWorker);
    await loadScript("https://unpkg.com/htmx-ext-sse@2.2.2/sse.js");
    trace.push({ type: "stage", stage: "sse-extension-loaded" });
    htmx.process(document.body);
    for (const element of document.querySelectorAll("[hx-get]")) {
        htmx.ajax("GET", element.getAttribute("hx-get"), {
            target: element,
            swap: "innerHTML",
        });
    }
    statusElement.textContent = "Rust/WASM browser runtime ready";
    trace.push({ type: "ready", databaseName });
    window.__WASM_CHAT_READY__ = true;
}

boot().catch((error) => {
    statusElement.textContent = `Browser stack failed: ${error.message}`;
    trace.push({ type: "error", message: error.message });
    window.__WASM_CHAT_READY__ = false;
});
