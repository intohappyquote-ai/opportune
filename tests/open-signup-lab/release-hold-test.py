"""Extend existing release packager tests without live data or SDK requests."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_package_static_site import OfflinePackageTests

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

    def test_hold_does_not_remove_prior_package(self):
        self.build()
        marker=self.root/"tests/open-signup-lab/DO_NOT_PACKAGE"
        marker.parent.mkdir(parents=True)
        marker.write_text("hold")
        self.rejected(self.output.parent/"second")
        self.assertTrue((self.output/"index.html").is_file())

if __name__=="__main__":
    unittest.main(verbosity=2)
