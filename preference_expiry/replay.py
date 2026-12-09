"""Run the study verifiers and compare their reports with the archived results."""
from functools import cache
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from ._archives import (
    ARCHIVES, check_archive, raw_inputs, regular_files, safe_directory,
    same_contents, sha256, unpack_archive,
)


VERIFIERS = {
    "main": "experiments.main.verify_results",
    "wording": "experiments.wording.verify",
    "wording-cap": "experiments.wording_cap.verify",
    "pilot": "experiments.pilot.replay",
}
REFERENCE_REPORTS = {
    "main": {"summary.json", "summary.md", "conditions.csv", "breakdowns.csv", "paired.csv", "repeated.csv"},
    "wording": {"summary.json", "provenance.json"},
    "wording-cap": {"summary.json"},
}


def find_repository():
    # A package installed into a Python environment can still run from the
    # artifact checkout; an editable checkout also works from another directory.
    for start in (Path.cwd(), Path(__file__).resolve().parent):
        for path in (start, *start.parents):
            if (path / "data/raw/SHA256SUMS").is_file() and (path / "experiments/pilot/replay.py").is_file():
                return path
    raise ValueError("Run this command from the extracted repository containing data/raw and experiments/.")


def check_reports(reference, reports, study):
    expected = regular_files(reference)
    actual = regular_files(reports)
    if study == "pilot":
        json_paths = {p for p in expected if p.suffix == ".json"}
        markdown_paths = {p for p in expected if p.suffix == ".md"}
        if len(json_paths) != 10 or len(markdown_paths) != 6 or actual != expected | {Path("headlines.md")}:
            raise ValueError(f"Unexpected pilot report inventory in {reports}")
        for p in sorted(json_paths):
            if json.loads((reference / p).read_text()) != json.loads((reports / p).read_text()):
                raise ValueError(f"Pilot result differs from its archived reference: {p}")
        return "10 pilot JSON reports matched as data; 6 Markdown reports and a headline summary generated"
    if expected != {Path(n) for n in REFERENCE_REPORTS[study]} or actual != expected:
        raise ValueError(f"Unexpected {study} report inventory in {reports} or {reference}")
    for p in sorted(expected):
        if not same_contents(reference / p, reports / p):
            raise ValueError(f"{study} report differs from its reference: {p}")
    noun = "report" if len(expected) == 1 else "reports"
    return f"{len(expected)} {study} {noun} matched byte for byte"


def publish(fresh, target):
    if target.is_symlink():
        raise ValueError(f"Refusing to replace symbolic link: {target}")
    if not target.exists():
        try:
            fresh.rename(target)
            return
        except OSError:
            if not target.is_dir() or target.is_symlink():
                raise
    new_files = regular_files(fresh)
    if target.is_dir() and new_files == regular_files(target):
        if all(same_contents(target / path, fresh / path) for path in new_files):
            return
    raise ValueError(f"Existing reports differ in {target}. Choose a fresh --output directory.")


def reproduce(study, output=None):
    repo = find_repository().resolve()
    output = (output or repo / "build").resolve()
    reserved = ("data", "results", "experiments", "preference_expiry", "analysis", "tests", "docs", "tools", ".git")
    if repo.is_relative_to(output) or any(output.is_relative_to(repo / name) for name in reserved):
        raise ValueError(f"Choose an output directory separate from the distributed sources and evidence: {output}")
    safe_directory(output)
    report_root = safe_directory(output / "reports")

    @cache
    def raw(name):
        return raw_inputs(repo, output, name)

    for name in VERIFIERS if study == "all" else (study,):
        print(f"Replaying {name} study...", flush=True)
        reference = repo / "results" / name
        with TemporaryDirectory(dir=report_root, prefix=f".{name}-") as temp:
            fresh = Path(temp) / name
            if name == "pilot":
                args = ["--output", str(fresh)]
            else:
                extra = []
                if name == "wording":
                    extra = ["--prior-fixtures", str(repo / "experiments/main/fixtures")]
                elif name == "wording-cap":
                    extra = ["--wording-root", str(raw("wording"))]
                args = ["--root", str(raw(name)), "--report-dir", str(fresh), *extra]
            subprocess.run([sys.executable, "-B", "-m", VERIFIERS[name], *args], cwd=repo, check=True)
            message = check_reports(reference, fresh, name)
            publish(fresh, report_root / name)
            print(f"Verified: {message}.", flush=True)
    print(f"Reproduced reports: {report_root}")
