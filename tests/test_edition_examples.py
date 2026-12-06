"""Reproduction drivers: exercise manifests without network access."""
from contextlib import redirect_stdout
import hashlib
import importlib.util
from io import BytesIO, StringIO
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]


def load_example(name):
    path = ROOT / "examples" / "riemann" / (name + ".py")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


class EditionExamplesTest(unittest.TestCase):
    def test_network_driver_uses_manifest_file_and_checks_hash(self):
        example = load_example("compare_editions")
        raw = b"theorem t : True := True.intro\n"
        editions = {k: ("owner/repo", "a" * 40, k, {"src/Main.lean": blob(raw)})
                    for k in ("original", "readable", "compact")}
        with TemporaryDirectory() as tmp, patch.object(example, "EDITIONS", editions), \
                patch.object(example, "urlopen", side_effect=lambda *a, **kw: BytesIO(raw)), \
                redirect_stdout(StringIO()):
            out = Path(tmp) / "out"
            example.main(["--out", str(out)])
            r = json.loads((out / "readable-vs-compact.json").read_text())
            self.assertEqual(r["data"]["counts"], {"same_captured_text": 1})
            for label in editions:
                self.assertTrue((out / label / "expected_blobs.json").is_file())
                r = json.loads((out / label / "analysis" / "analysis.json").read_text())
                self.assertTrue(r["provenance"]["source_hashes_checked"])
                self.assertTrue(r["provenance"]["manifest_complete"])

    @unittest.skipUnless(shutil.which("git"), "git required for manifest integration test")
    def test_prepared_checkout_driver(self):
        example = load_example("compare_short_editions")
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            p = Path(tmp)
            repo = p / "upstream"
            repo.mkdir()
            def git(*args):
                return subprocess.check_output(["git", "-C", str(repo), *args],
                                               stderr=subprocess.STDOUT, text=True).strip()
            git("init", "-q")
            for prefix in example.EDITIONS.values():
                path = repo / prefix / "Main.lean"
                path.parent.mkdir(parents=True)
                path.write_text("theorem riemannHypothesis : True := True.intro\n")
            git("add", ".")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "commit", "-qm", "fixture")
            rev = git("rev-parse", "HEAD")
            with patch.object(example, "REVISION", rev):
                out = p / "out"
                example.main(["--checkout", str(repo), "--out", str(out)])
                r = json.loads((out / "edition-structure.json").read_text())
                self.assertEqual(r["data"]["name_counts"], {"shared_unique_names": 1})
                self.assertEqual(r["data"]["same_name_field_counts"]["body_equal"], 1)
                self.assertEqual(r["data"]["left_inventory"]["files"], 1)
                self.assertEqual(r["data"]["right_inventory"]["source_lines"], 1)
                metrics = json.loads((out / "run-metrics.json").read_text())
                self.assertTrue(metrics["compact"]["source_hashes_checked"])
                with self.assertRaises(FileExistsError):
                    example.main(["--checkout", str(repo), "--out", str(out)])


if __name__ == "__main__":
    unittest.main()
