"""Extend existing release packager tests without live data or SDK requests."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_package_static_site import OfflinePackageTests, write_json, manifest

class ReleaseHoldTests(OfflinePackageTests):
    def test_branch_hold_blocks_package(self):
        p=self.root/"tests/open-signup-lab/DO_NOT_PACKAGE"
        p.parent.mkdir(parents=True)
        p.write_text("release hold")
        self.rejected()
        self.sdk_mock.assert_not_called()

    def test_fixture_code_cannot_enter_public_package(self):
        for name,marker in (
            ("web/saved-sync.mjs","fixture saved quota reached"),
            ("web/account.mjs","Browser-side retry guard only."),
            ("web/account.mjs","fixture_accept_policy"),
            ("index.html","tests/open-signup-lab/signup-preview.html"),
        ):
            p=self.root/name
            original=p.read_text()
            p.write_text(original+"\n"+marker)
            self.rejected()
            self.sdk_mock.assert_not_called()
            p.write_text(original)
        self.build()

    def test_new_held_seams_block_independently_without_branch_marker(self):
        for name, marker in (
            ("web/account.mjs", "mountHeldExport"),
            ("web/account.mjs", "mountHeldPolicy"),
            ("index.html", "opportune:held-write-blocked"),
            ("web/account.mjs", "fixture_export_own_app_data"),
            ("index.html", "heldMemberExport"),
            ("index.html", "heldMemberPolicy"),
            ("web/account.mjs", "member-export-mount.mjs"),
            ("web/account.mjs", "member-policy-mount.mjs"),
            ("web/account.mjs", "mountHeldPreLogin"),
            ("web/account.mjs", "pre-login-mount.mjs"),
            ("index.html", "heldLegalFooter"),
        ):
            with self.subTest(marker=marker):
                p = self.root / name
                original = p.read_text()
                p.write_text(original + "\n" + marker)
                try:
                    self.rejected()
                    self.sdk_mock.assert_not_called()
                finally:
                    p.write_text(original)
        self.build()

    def test_actual_partial_candidate_rejected_before_sdk_even_with_enabled_auth(self):
        self.build()
        before = manifest(self.output)
        write_json(self.root / "web/auth-config.json", {
            **self.config, "enabled": True,
            "projectUrl": "https://fixture.supabase.co",
            "publishableKey": "sb_publishable_fixture",
        })
        source_root = Path(__file__).resolve().parents[2]
        for name in ("index.html", "web/account.mjs"):
            with self.subTest(asset=name):
                p = self.root / name
                original = p.read_text()
                source = (source_root / name).read_text()
                # Isolate the new guard from the earlier retry marker.
                source = source.replace("Browser-side retry guard only.", "Earlier retry note removed.")
                p.write_text(source)
                try:
                    dest = self.output.parent / "rejected-partial"
                    with self.assertRaisesRegex(ValueError, "Unreviewed signup fixture code"):
                        self.build(dest)
                    self.assertFalse(dest.exists())
                    self.sdk_mock.assert_not_called()
                    self.assertEqual(manifest(self.output), before)
                finally:
                    p.write_text(original)

    def test_hold_does_not_remove_prior_package(self):
        self.build()
        marker=self.root/"tests/open-signup-lab/DO_NOT_PACKAGE"
        marker.parent.mkdir(parents=True)
        marker.write_text("hold")
        self.rejected(self.output.parent/"second")
        self.assertTrue((self.output/"index.html").is_file())

if __name__=="__main__":
    unittest.main(verbosity=2)
