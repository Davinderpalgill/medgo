"""Build a clean MedGO release zip that is safe to hand to someone else.

    python scripts/make_release.py            ->  medgo-release-YYYYMMDD.zip next to the project

Only source code and deployment files go in. Dev databases and their backups, uploaded media, virtualenvs,
node_modules, build output, caches and every .env file are left out (the .env.example is kept).
"""
import re
import sys
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".venv", "venv", "node_modules", "dist", "__pycache__", ".pytest_cache", ".git", "media",
             "staticfiles", ".idea", ".vscode"}
SKIP_SUFFIXES = {".pyc", ".sqlite3", ".log", ".pem"}
SKIP_NAMES = {".DS_Store", "Thumbs.db"}


def wanted(path: Path) -> bool:
    rel = path.relative_to(ROOT)
    if any(part in SKIP_DIRS for part in rel.parts[:-1]):
        return False
    name = path.name
    if name in SKIP_NAMES or path.suffix in SKIP_SUFFIXES or ".sqlite3" in name:
        return False
    if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
        return False
    return True


def public_registry(lock: str) -> str:
    """A lockfile made behind a company npm mirror names that mirror in every download URL. Point the
    URLs at the public registry so the recipient can install (the integrity hashes stay valid)."""
    return re.sub(r'https://[^"/]+/artifactory/api/npm/[^/"]+/', "https://registry.npmjs.org/", lock)


def main() -> None:
    out = ROOT.parent / f"medgo-release-{date.today():%Y%m%d}.zip"
    files = sorted(p for p in ROOT.rglob("*") if p.is_file() and wanted(p) and p != out)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in files:
            arc = Path("medgo") / p.relative_to(ROOT)
            if p.name == "package-lock.json":
                zf.writestr(str(arc), public_registry(p.read_text(encoding="utf-8")))
            else:
                zf.write(p, arc)
    print(f"{out}  ({len(files)} files, {out.stat().st_size / 1024:.0f} KB)")
    if "--list" in sys.argv:
        print("\n".join(str(p.relative_to(ROOT)) for p in files))


if __name__ == "__main__":
    main()
