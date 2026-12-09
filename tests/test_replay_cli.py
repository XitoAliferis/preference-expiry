"""Regression checks for offline replay, using small archives and temporary directories."""
from hashlib import sha256
import io
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import call, patch

from preference_expiry import replay


def write_archive(path, name="fixtures/example.json", payload=b"{}\n", link=None):
    with tarfile.open(path, "w:gz") as archive:
        entry = tarfile.TarInfo(name)
        if link:
            entry.type = tarfile.SYMTYPE
            entry.linkname = link
            archive.addfile(entry)
        else:
            entry.size = len(payload)
            archive.addfile(entry, io.BytesIO(payload))


class ReplayTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def test_extraction_rejects_escape_and_links(self):
        destination = self.root / "raw"
        destination.mkdir()
        archive = self.root / "example.tar.gz"
        for name, link in [("../outside", None), ("C:/outside", None), ("leak", "../outside")]:
            with self.subTest(name=name):
                write_archive(archive, name=name, link=link)
                with self.assertRaises(ValueError):
                    replay.unpack_archive(archive, destination)
                self.assertFalse((self.root / "outside").exists())
                self.assertFalse((destination / "leak").is_symlink())

    def test_repeat_verifies_cache_and_preserves_modified_files(self):
        raw = self.root / "data/raw"
        raw.mkdir(parents=True)
        checksums = []
        for name in replay.ARCHIVES.values():
            archive = raw / name
            write_archive(archive)
            checksums.append(f"{sha256(archive.read_bytes()).hexdigest()}  {name}\n")
        (raw / "SHA256SUMS").write_text("".join(checksums))
        output = self.root / "build"
        cache = replay.raw_inputs(self.root, output, "main")
        self.assertEqual(replay.raw_inputs(self.root, output, "main"), cache)
        changed = cache / "fixtures/example.json"
        changed.write_bytes(b"[]\n")
        with self.assertRaisesRegex(ValueError, "Cached input changed"):
            replay.raw_inputs(self.root, output, "main")
        self.assertEqual(changed.read_bytes(), b"[]\n")

    def test_bad_checksum_publishes_nothing(self):
        raw = self.root / "data/raw"
        raw.mkdir(parents=True)
        write_archive(raw / replay.ARCHIVES["main"])
        (raw / "SHA256SUMS").write_text("".join("0" * 64 + "  " + n + "\n" for n in replay.ARCHIVES.values()))
        output = self.root / "build"
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            replay.raw_inputs(self.root, output, "main")
        self.assertFalse((output / "raw/main").exists())

    def test_missing_archive_identifies_the_release_input(self):
        raw = self.root / "data/raw"
        raw.mkdir(parents=True)
        (raw / "SHA256SUMS").write_text("".join("0" * 64 + "  " + n + "\n" for n in replay.ARCHIVES.values()))
        with self.assertRaisesRegex(FileNotFoundError, "supplementary ZIP") as raised:
            replay.raw_inputs(self.root, self.root / "build", "main")
        self.assertEqual(Path(raised.exception.filename), raw / replay.ARCHIVES["main"])
        self.assertFalse((self.root / "build").exists())

    def test_publishing_does_not_replace_existing_user_results(self):
        new, existing = self.root / "new", self.root / "existing"
        for directory in (new, existing):
            directory.mkdir()
            (directory / "summary").write_text("expected")
        replay.publish(new, existing)
        (existing / "summary").write_text("my notes")
        with self.assertRaisesRegex(ValueError, "Existing reports differ"):
            replay.publish(new, existing)
        self.assertEqual((existing / "summary").read_text(), "my notes")

    def test_cannot_replay_into_a_reference_directory(self):
        with patch.object(replay, "find_repository", return_value=self.root):
            with self.assertRaisesRegex(ValueError, "separate from"):
                replay.reproduce("wording", self.root / "results/wording")
        self.assertFalse((self.root / "results").exists())

    def test_byte_comparison_detects_changed_main_report(self):
        expected, actual = self.root / "expected", self.root / "actual"
        for folder in (expected, actual):
            folder.mkdir()
            for name in replay.REFERENCE_REPORTS["main"]:
                (folder / name).write_text(name)
        (actual / "conditions.csv").write_text("incorrect")
        with self.assertRaisesRegex(ValueError, "conditions.csv"):
            replay.check_reports(expected, actual, "main")

    def test_standalone_cap_replay_loads_both_ceilings_and_checks_the_reference(self):
        reference = self.root / "results/wording-cap"
        reference.mkdir(parents=True)
        (reference / "summary.json").write_text('{"passes": 2}')
        output = self.root / "build"

        def run_comparison(command, cwd, check):
            self.assertEqual(cwd, self.root.resolve())
            self.assertTrue(check)
            self.assertIn("experiments.wording_cap.verify", command)
            for flag, name in (("--root", "wording-cap"), ("--wording-root", "wording")):
                self.assertEqual(Path(command[command.index(flag) + 1]), output / "raw" / name)
            reports = Path(command[command.index("--report-dir") + 1])
            reports.mkdir()
            (reports / "summary.json").write_bytes((reference / "summary.json").read_bytes())

        with patch.object(replay, "find_repository", return_value=self.root), \
             patch.object(replay, "raw_inputs", side_effect=lambda repo, dest, name: dest / "raw" / name) as inputs, \
             patch.object(replay.subprocess, "run", side_effect=run_comparison):
            replay.reproduce("wording-cap", output)
        self.assertEqual(inputs.call_args_list, [call(self.root, output, name) for name in ("wording", "wording-cap")])
        self.assertEqual((output / "reports/wording-cap/summary.json").read_bytes(),
                         (reference / "summary.json").read_bytes())


if __name__ == "__main__":
    unittest.main()
