"""Offline release-package guards. No live data, credentials, network or deploy."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("packager", ROOT / "scripts/package-static-site.py")
packager = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(packager)

# Independent release allowlist: intentional scope changes require updating
# this reviewed expectation, not just the implementation under test.
APPROVED_FILES = (
    "index.html", "opportunities.json", "conditions.json", "median-income.json",
    "lite/index.json", "lite/conditions-lite.json",
    "web/unified-search.mjs", "web/external-feed.mjs",
    "web/interest-recommendations.mjs", "web/opportunity-tracker.mjs",
    "web/account.mjs", "web/saved-sync.mjs", "web/account-interests.mjs",
    "web/account-profile.mjs", "web/auth-config.json",
)


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def manifest(path):
    return {
        p.relative_to(path).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in path.rglob("*") if p.is_file()
    }


class OfflinePackageTests(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        self.root = Path(self.work.name) / "input"
        self.root.mkdir()
        self.output = Path(self.work.name) / "output"
        # A network attempt is a test failure, even if an enabled config is
        # accidentally introduced into this synthetic fixture.
        self.sdk = patch.object(packager, "install_auth_sdk", side_effect=AssertionError("Network prohibited"))
        self.sdk_mock = self.sdk.start()
        self.addCleanup(self.sdk.stop)
        self.ids = ["fixture-a", "fixture-b", "fixture-c"]
        for name in APPROVED_FILES:
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("synthetic fixture asset: " + name, encoding="utf-8")
        self.index = {
            "totalCount": len(self.ids),
            "updatedAt": "2026-12-21T00:00:00Z",
            "data": [{"서비스ID": i, "서비스명": "가상 공고"} for i in self.ids],
            "detailShards": {},
        }
        for bucket, ident in zip(("aa", "bb", "cc"), self.ids):
            content = json.dumps({ident: {"fixture": True}}).encode("utf-8")
            name = f"details/{bucket}-{hashlib.sha256(content).hexdigest()[:24]}.json"
            path = self.root / "lite" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            self.index["detailShards"][bucket] = name
        self.conditions = {"updatedAt": self.index["updatedAt"], "data": {i: {} for i in self.ids}}
        for name, data in (("lite/index.json", self.index), ("opportunities.json", self.index),
                           ("lite/conditions-lite.json", self.conditions), ("conditions.json", self.conditions),
                           ("median-income.json", {"fixture": True})):
            write_json(self.root / name, data)
        self.config = {"enabled": False, "projectUrl": "", "publishableKey": "",
                       "siteOrigin": packager.AUTH_ORIGIN}
        write_json(self.root / "web/auth-config.json", self.config)
        self.canaries = (
            "docs/privacy-policy-release-draft-ko.md", "tests/legal-preview/preview.html",
            "tests/audit-lab/synthetic.json", "publication/kstartup.json",
            "normalized/kstartup.json", "experiment/search-index.json", ".env",
        )
        for name in self.canaries:
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("FIXTURE_NOT_FOR_RELEASE", encoding="utf-8")

    def build(self, dest=None):
        return packager.package(self.root, self.output if dest is None else dest)

    def rejected(self, dest=None):
        dest = self.output if dest is None else dest
        with self.assertRaises(ValueError):
            self.build(dest)
        self.assertFalse(dest.exists())

    def test_allowlist_and_counts(self):
        result = self.build()
        names = set(manifest(self.output))
        self.assertEqual(set(packager.FILES), set(APPROVED_FILES))
        expected = set(APPROVED_FILES) | {"lite/" + p for p in self.index["detailShards"].values()} | {".nojekyll"}
        self.assertEqual(names, expected)
        self.assertEqual(result["records"], len(self.ids))
        self.assertEqual(result["files"], len(names))

    def test_exact_copied_bytes(self):
        source = manifest(self.root)
        self.build()
        output = manifest(self.output)
        self.assertEqual({p: h for p, h in output.items() if p != ".nojekyll"},
                         {p: source[p] for p in output if p != ".nojekyll"})

    def test_drafts_labs_raw_data_and_secret_canaries_excluded(self):
        result = self.build()
        self.assertFalse(result["externalFeedIncluded"])
        for name in self.canaries:
            self.assertFalse((self.output / name).exists())
        self.assertTrue(all(b"FIXTURE_NOT_FOR_RELEASE" not in p.read_bytes()
                            for p in self.output.rglob("*") if p.is_file()))

    def test_disabled_auth_does_not_download_sdk(self):
        self.build()
        self.sdk_mock.assert_not_called()
        self.assertFalse((self.output / "web/vendor").exists())

    def test_source_unchanged(self):
        before = manifest(self.root)
        self.build()
        self.assertEqual(manifest(self.root), before)

    def test_existing_output_preserved(self):
        self.build()
        before = manifest(self.output)
        with self.assertRaises(ValueError):
            self.build()
        self.assertEqual(manifest(self.output), before)

    def test_tampered_shard_rejected(self):
        shard = self.root / "lite" / self.index["detailShards"]["aa"]
        shard.write_bytes(shard.read_bytes() + b" ")
        self.rejected()

    def test_mismatched_snapshot_ids_rejected(self):
        broken = {**self.index, "data": self.index["data"][:-1]}
        write_json(self.root / "opportunities.json", broken)
        self.rejected()

    def test_mismatched_snapshot_dates_rejected(self):
        broken = {**self.conditions, "updatedAt": "2026-12-20T00:00:00Z"}
        write_json(self.root / "conditions.json", broken)
        self.rejected()

    def test_disabled_auth_with_credential_rejected(self):
        write_json(self.root / "web/auth-config.json", {**self.config, "publishableKey": "fixture-secret"})
        self.rejected()
        self.sdk_mock.assert_not_called()

    def test_failed_build_leaves_prior_package_unchanged(self):
        self.build()
        before = manifest(self.output)
        shard = self.root / "lite" / self.index["detailShards"]["aa"]
        shard.write_bytes(shard.read_bytes() + b" ")
        self.rejected(Path(self.work.name) / "rejected")
        self.assertEqual(manifest(self.output), before)

    def test_rebuild_byte_identical(self):
        self.build()
        other = Path(self.work.name) / "recovery"
        self.build(other)
        self.assertEqual(manifest(self.output), manifest(other))


if __name__ == "__main__":
    unittest.main()
