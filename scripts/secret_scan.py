"""Fail if a local secret appears in a file git would add."""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = [ROOT / ".env", ROOT / "infra" / "lab.env", ROOT / "infra" / "sandbox.env"]


def secrets() -> set[str]:
    found: set[str] = set()
    paths = list(SOURCES)
    cache = ROOT / ".cache" / "runs"
    if cache.exists():
        paths.extend(cache.glob("*.json"))
    for path in paths:
        if not path.exists():
            continue
        for line in path.read_text(errors="ignore").splitlines():
            if "=" not in line:
                continue
            key, value = line.split("=", 1)
            value = value.strip().strip('"')
            name = key.strip().removeprefix("export ").upper()
            if len(value) >= 16 and any(part in name for part in ("KEY", "TOKEN", "SECRET", "PASSWORD")):
                found.add(value)
    return found


def listed_files() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )
    return [ROOT / line for line in result.stdout.splitlines() if line]


def main() -> None:
    needles = secrets()
    hits: list[str] = []
    for path in listed_files():
        if not path.is_file() or path.stat().st_size > 5_000_000:
            continue
        try:
            text = path.read_text(errors="ignore")
        except OSError:
            continue
        for needle in needles:
            if needle in text:
                hits.append(str(path.relative_to(ROOT)))
                break
    if hits:
        print("secret found in:")
        print("\n".join(hits))
        raise SystemExit(1)
    print(f"scanned {len(list(listed_files()))} files, no secrets")


if __name__ == "__main__":
    main()
