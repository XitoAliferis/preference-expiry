"""Check and extract the frozen prediction archives used by the offline replay."""
import hashlib
from pathlib import Path, PurePosixPath, PureWindowsPath
import shutil
import tarfile
from tempfile import TemporaryDirectory


ARCHIVES = {
    "main": "verified-study.tar.gz",
    "wording": "wording-study.tar.gz",
    "wording-cap": "wording-cap-study.tar.gz",
}


def sha256(stream):
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(1 << 20), b""):
        digest.update(block)
    return digest.hexdigest()


def same_contents(left, right):
    with left.open("rb") as a, right.open("rb") as b:
        return sha256(a) == sha256(b)


def check_archive(raw, filename):
    records = {}
    for line in (raw / "SHA256SUMS").read_text().splitlines():
        expected, name = line.split()
        if name in records:
            raise ValueError(f"Duplicate archive checksum for {name}")
        records[name] = expected
    if records.keys() != set(ARCHIVES.values()):
        raise ValueError("Archive checksum manifest disagrees with the expected study archives")
    archive = raw / filename
    try:
        stream = archive.open("rb")
    except FileNotFoundError as error:
        raise FileNotFoundError(
            error.errno,
            f"Copy {filename} from the supplementary ZIP's preference-expiry/data/raw/ "
            "directory to the missing archive path and rerun",
            error.filename,
        ) from error
    with stream:
        if sha256(stream) != records[filename]:
            raise ValueError(f"Archive checksum mismatch: {archive}")
    return archive


def safe_directory(path):
    if path.is_symlink():
        raise ValueError(f"Expected a directory, found a symbolic link: {path}")
    path.mkdir(parents=True, exist_ok=True)
    return path


def regular_files(directory):
    paths = set()
    for item in directory.rglob("*"):
        if item.is_symlink() or not (item.is_dir() or item.is_file()):
            raise ValueError(f"Unexpected file type in {directory}: {item}")
        if item.is_file():
            paths.add(item.relative_to(directory))
    return paths


def unpack_archive(archive, destination, verify_existing=False):
    """Stream regular files and directories only; never execute archived code."""
    inventory = set()
    # Check the whole cache for symlinks before opening any member.
    existing = regular_files(destination) if verify_existing else None
    with tarfile.open(archive, "r|gz") as stream:
        for member in stream:
            relative = PurePosixPath(member.name)
            if (relative.is_absolute() or ".." in relative.parts or not relative.parts
                    or "\\" in member.name or PureWindowsPath(member.name).drive):
                raise ValueError(f"Unexpected archive path: {member.name}")
            path = destination.joinpath(*relative.parts)
            if member.isdir():
                if not verify_existing:
                    path.mkdir(parents=True, exist_ok=True)
                elif not path.is_dir():
                    raise ValueError(f"Missing cached directory: {path}")
                continue
            if not member.isfile() or relative in inventory:
                raise ValueError(f"Unexpected or duplicate archive member: {member.name}")
            inventory.add(relative)
            with stream.extractfile(member) as source:
                if verify_existing:
                    if not path.is_file() or path.stat().st_size != member.size:
                        raise ValueError(f"Cached input missing or changed: {path}. Choose a fresh --output directory.")
                    with path.open("rb") as cached:
                        if sha256(source) != sha256(cached):
                            raise ValueError(f"Cached input changed: {path}. Choose a fresh --output directory.")
                else:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with path.open("xb") as target:
                        shutil.copyfileobj(source, target, length=1 << 20)
    if verify_existing and existing != inventory:
        raise ValueError(f"Cached input file inventory differs: {destination}. Choose a fresh --output directory.")


def raw_inputs(repo, output, study):
    archive = check_archive(repo / "data/raw", ARCHIVES[study])
    raw_root = safe_directory(output / "raw")
    target = raw_root / study
    if target.is_symlink():
        raise ValueError(f"Refusing to follow symbolic link: {target}")
    if not target.exists():
        with TemporaryDirectory(dir=raw_root, prefix=f".{study}-") as temp:
            fresh = Path(temp) / study
            fresh.mkdir()
            unpack_archive(archive, fresh)
            try:
                fresh.rename(target)
                return target
            except OSError:
                if not target.is_dir() or target.is_symlink():
                    raise
                # Another replay may have published the same complete extraction.
    unpack_archive(archive, target, verify_existing=True)
    return target
