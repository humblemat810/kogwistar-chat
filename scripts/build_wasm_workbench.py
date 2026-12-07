"""Build and assemble the Rust/WASM browser pack served by the chat app."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path


DEFAULT_WORKBENCH_REVISION = "d448718e9373eaa5aef08aeab1a070200aa8acab"
RUNTIME_FILES = ("sw.js", "worker.js", "sse_shim.mjs")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def assemble_pack(
    workbench_root: Path,
    output_root: Path,
    *,
    revision: str,
) -> dict[str, object]:
    """Copy the browser runtime and generated dependencies into one pack."""

    workbench_root = workbench_root.resolve()
    output_root = output_root.resolve()
    browser_root = workbench_root / "crates" / "kogwistar-wasm-workbench" / "browser"
    package_root = browser_root / "pkg"
    pglite_root = workbench_root / "node_modules" / "@electric-sql" / "pglite" / "dist"
    for required in (browser_root, package_root, pglite_root):
        if not required.exists():
            raise FileNotFoundError(f"required workbench asset is missing: {required}")

    if output_root.exists():
        shutil.rmtree(output_root)
    output_root.mkdir(parents=True)
    for relative in RUNTIME_FILES:
        shutil.copy2(browser_root / relative, output_root / relative)
    shutil.copytree(package_root, output_root / "pkg")
    shutil.copytree(pglite_root, output_root / "vendor" / "pglite")

    manifest: dict[str, object] = {
        "workbench_revision": revision,
        "runtime": {},
        "wasm": {},
    }
    runtime_manifest = manifest["runtime"]
    wasm_manifest = manifest["wasm"]
    assert isinstance(runtime_manifest, dict)
    assert isinstance(wasm_manifest, dict)
    for relative in RUNTIME_FILES:
        runtime_manifest[relative] = _sha256(output_root / relative)
    for path in sorted((output_root / "pkg").glob("*.wasm")):
        wasm_manifest[path.name] = _sha256(path)
    (output_root / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def _git_revision(repo: Path) -> str:
    return subprocess.check_output(
        [
            "git",
            "-c",
            f"safe.directory={repo}",
            "-C",
            str(repo),
            "rev-parse",
            "HEAD",
        ],
        text=True,
    ).strip()


def build_pack(
    workbench_root: Path,
    output_root: Path,
    *,
    revision: str,
    skip_build: bool,
) -> dict[str, object]:
    workbench_root = workbench_root.resolve()
    actual_revision = _git_revision(workbench_root)
    if actual_revision != revision:
        raise RuntimeError(
            f"workbench revision mismatch: expected {revision}, found {actual_revision}"
        )
    if not (workbench_root / "node_modules" / "@electric-sql" / "pglite").is_dir():
        subprocess.run(
            ["npm", "ci", "--no-audit", "--no-fund"],
            cwd=workbench_root,
            check=True,
        )
    if not skip_build:
        subprocess.run(
            ["node", "scripts/build-wasm.mjs"],
            cwd=workbench_root,
            check=True,
        )
    return assemble_pack(workbench_root, output_root, revision=revision)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--workbench-repo",
        type=Path,
        default=Path(__file__).resolve().parents[2] / "kogwistar-wasm-workbench",
    )
    parser.add_argument("--revision", default=DEFAULT_WORKBENCH_REVISION)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "static" / "wasm",
    )
    parser.add_argument("--skip-build", action="store_true")
    args = parser.parse_args()
    manifest = build_pack(
        args.workbench_repo,
        args.output,
        revision=args.revision,
        skip_build=args.skip_build,
    )
    print(json.dumps(manifest, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
