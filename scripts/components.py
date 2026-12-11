"""Generate docs/COMPONENTS.md: every runtime component with version, source and licence (rule 10.7).

    uv run python scripts/components.py
"""

import json
import subprocess
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEV_PY = {"pytest", "pytest-asyncio", "ruff", "pip-audit", "respx", "iniconfig", "pluggy", "pygments",
          "cachecontrol", "cyclonedx-python-lib", "pip-api", "pip-requirements-parser", "py-serializable",
          "requests", "rich", "toml", "tomli-w", "msgpack", "license-expression", "boolean-py", "defusedxml-dev",
          "markdown-it-py", "mdurl", "packageurl-python", "sortedcontainers", "platformdirs", "filelock",
          "pyparsing", "charset-normalizer", "urllib3", "packaging", "certifi", "idna"}


def py_license(dist: metadata.Distribution) -> str:
    meta = dist.metadata
    expr = meta.get("License-Expression")
    if expr:
        return expr
    classifiers = [c.split(" :: ")[-1] for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
    if classifiers:
        return ", ".join(dict.fromkeys(classifiers))
    lic = (meta.get("License") or "").strip().splitlines()
    return lic[0][:60] if lic else "see project"


def python_rows() -> list[tuple[str, str, str, str]]:
    runtime = subprocess.run(["uv", "export", "--no-dev", "--no-hashes", "--no-emit-project"], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout
    names = {line.split("==")[0].strip().lower() for line in runtime.splitlines()
             if "==" in line and not line.startswith("#")}
    rows = []
    for name in sorted(names):
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            continue
        rows.append((dist.metadata["Name"], dist.version, f"https://pypi.org/project/{name}/", py_license(dist)))
    return rows


def node_rows() -> list[tuple[str, str, str, str]]:
    out = subprocess.run("npm ls --omit=dev --all --json", cwd=ROOT / "frontend", capture_output=True, text=True, check=False,
                         shell=True).stdout
    seen: dict[str, tuple[str, str, str, str]] = {}

    def walk(deps: dict) -> None:
        for name, info in (deps or {}).items():
            version = info.get("version", "")
            pkg = ROOT / "frontend" / "node_modules" / name / "package.json"
            lic = "see project"
            if pkg.exists():
                data = json.loads(pkg.read_text(encoding="utf-8"))
                raw = data.get("license") or data.get("licenses")
                lic = raw if isinstance(raw, str) else json.dumps(raw)
            seen[name] = (name, version, f"https://www.npmjs.com/package/{name}", lic)
            walk(info.get("dependencies"))

    walk(json.loads(out).get("dependencies"))
    return sorted(seen.values())


EXTRA = [
    ("SQLite", "3 (bundled with Python)", "https://sqlite.org", "Public domain", "database"),
    ("Caddy", "2.x", "https://caddyserver.com", "Apache-2.0", "HTTPS reverse proxy (server)"),
    ("ntfy", "2.x", "https://github.com/binwiederhier/ntfy", "Apache-2.0 / GPL-2.0", "self-hosted push (server)"),
    ("espeak-ng (optional)", "1.5x", "https://github.com/espeak-ng/espeak-ng", "GPL-3.0", "text-to-speech, separate process"),
    ("Plus Jakarta Sans", "via @fontsource", "https://github.com/tokotype/PlusJakartaSans", "OFL-1.1", "typeface"),
]
DATA = [
    ("MAGMA Indonesia API (PVMBG)", "Open API v2", "dokumentasi API resmi dari panitia (tidak dipublikasikan)",
     "Data owned by MAGMA/PVMBG; shown with attribution", "primary data source"),
    ("MAGMA WMS layers (pmbgi workspace)", "-", "https://vsi.esdm.go.id/data/api/public/geohazard/map-layer/wms",
     "MAGMA/PVMBG, attribution", "KRB, forecast, susceptibility maps"),
    ("BMKG nowcast CAP", "-", "https://www.bmkg.go.id/alerts/nowcast/id", "Public domain (feed copyright field)",
     "supporting heavy-rain trigger"),
    ("cahyadsn/wilayah + wilayah_boundaries", "2026", "https://github.com/cahyadsn/wilayah_boundaries", "MIT",
     "village codes and polygons"),
    ("OpenStreetMap tiles", "-", "https://tile.openstreetmap.org", "ODbL (data), tile usage policy",
     "basemap, attribution shown"),
    ("Desa bersaudara list", "Nov 2020", "https://borobudurnews.com/daftar-desa-desa-di-magelang-yang-jadi-lokasi-pengungsian/",
     "Public information (BPBD Kab. Magelang)", "sister-village pairs"),
    ("Permen ESDM 15/2011 level definitions", "2011", "https://jdih.esdm.go.id/dokumen/download?id=permen+ESDM+15+2011.pdf",
     "Public regulation", "status glossary"),
]
INFRA = [
    ("Microsoft Azure (Azure for Students VM)", "-", "https://azure.microsoft.com", "Proprietary service",
     "hosting only; the app runs on any Linux server"),
    ("Let's Encrypt", "-", "https://letsencrypt.org", "Free CA service", "TLS certificates via Caddy"),
    ("Browser Web Push services", "-", "-", "Proprietary (per browser)", "not used; ntfy is the push channel"),
]


def table(rows, header) -> str:
    lines = [f"| {' | '.join(header)} |", f"|{'---|' * len(header)}"]
    lines += [f"| {' | '.join(str(c) for c in r)} |" for r in rows]
    return "\n".join(lines)


def main() -> None:
    out = ["# Components and licences", "",
           "Generated by `scripts/components.py`. Rule 10: every runtime component is open source with a clear licence.",
           "Development tools (editor, AI assistant, test and lint tools, OS) are not runtime components.", "",
           "## Backend (Python runtime)", "", table(python_rows(), ["Name", "Version", "Source", "Licence"]), "",
           "## Frontend (JavaScript runtime)", "", table(node_rows(), ["Name", "Version", "Source", "Licence"]), "",
           "## Server components", "", table(EXTRA, ["Name", "Version", "Source", "Licence", "Role"]), "",
           "## Data", "", table(DATA, ["Name", "Version", "Source", "Licence / terms", "Role"]), "",
           "## Infrastructure (disclosed)", "", table(INFRA, ["Name", "Version", "Source", "Terms", "Role"]), ""]
    (ROOT / "docs" / "COMPONENTS.md").write_text("\n".join(out), encoding="utf-8")
    print("wrote docs/COMPONENTS.md")


if __name__ == "__main__":
    main()
