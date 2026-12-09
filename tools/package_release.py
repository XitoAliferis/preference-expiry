"""Build the reviewer ZIP from this source tree and its checksummed raw archives."""
import argparse
from hashlib import sha256
from pathlib import Path, PurePosixPath
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parent.parent
PREFIX = "preference-expiry/"
RAW_MANIFEST = Path("data/raw/SHA256SUMS")


def read_manifest(path):
    entries = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        parts = PurePosixPath(name)
        if parts.is_absolute() or ".." in parts.parts or name in entries or len(digest) != 64:
            raise ValueError(f"Invalid entry in {path}: {name}")
        entries[name] = digest
    return entries


def source_files():
    if (ROOT / ".git").exists():
        tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
        return {name.decode("utf-8") for name in tracked.split(b"\0") if name}
    return set(read_manifest(ROOT / "SHA256SUMS"))


def build(output):
    raw = {str(RAW_MANIFEST.parent / name): digest
           for name, digest in read_manifest(ROOT / RAW_MANIFEST).items()}
    names = (source_files() | set(raw)) - {"SHA256SUMS"}
    if not {"README.md", "preference_expiry/replay.py", str(RAW_MANIFEST)} <= names:
        raise ValueError("Missing release sources. Stage new files before building a Git checkout.")
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    if output in {(ROOT / name).resolve() for name in names | {"SHA256SUMS"}}:
        raise ValueError("Choose an output path outside the release inputs.")
    with TemporaryDirectory(dir=output.parent) as staging:
        temp = Path(staging) / "release.zip"
        sums = []
        with ZipFile(temp, "w") as archive:
            for name in sorted(names):
                path = ROOT / name
                if path.is_symlink() or not path.is_file():
                    raise ValueError(f"Missing or non-regular release input: {name}")
                info = ZipInfo(PREFIX + name)
                info.create_system = 3
                info.external_attr = (0o100755 if name.endswith((".sh", ".sbatch")) else 0o100644) << 16
                info.compress_type = ZIP_STORED if name in raw else ZIP_DEFLATED
                digest = sha256()
                with path.open("rb") as src, archive.open(info, "w") as dest:
                    for block in iter(lambda: src.read(1 << 20), b""):
                        digest.update(block)
                        dest.write(block)
                if name in raw and digest.hexdigest() != raw[name]:
                    raise ValueError(f"Raw archive differs from the recorded digest: {name}")
                sums.append(f"{digest.hexdigest()}  {name}\n")
            archive.writestr(ZipInfo(PREFIX + "SHA256SUMS"), "".join(sums), compress_type=ZIP_DEFLATED)
        with ZipFile(temp) as check:
            bad = check.testzip()
            if bad:
                raise ValueError(f"ZIP integrity check failed for {bad}")
        temp.replace(output)
    print(f"{output}  ({len(names) + 1} files, {output.stat().st_size:,} bytes)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist/preference-expiry.zip")
    build(parser.parse_args().output)
