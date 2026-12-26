import importlib.util
from pathlib import Path
import unittest,json
s=importlib.util.spec_from_file_location("audit",Path(__file__).resolve().parents[1]/"scripts/audit-youth-metadata.py")
m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
def row():
    return {"id":"youth:secret-id","title":"secret-title","source":{"key":"youth","recordId":"secret-id","url":"https://www.youthcenter.go.kr/example"},"application":{"status":"dated"},"sourceDetails":{"secret":"secret-body"}}
class Tests(unittest.TestCase):
    def test_aggregate_only(self):
        r=m.audit({"data":[row()]})
        self.assertFalse(r["publicationAuthorized"])
        self.assertEqual(r["counts"]["official_source_link"],1)
        self.assertNotIn("secret",json.dumps(r))
    def test_spoofed_links(self):
        for u in ["https://youthcenter.go.kr.evil.invalid","https://user@youthcenter.go.kr","http://youthcenter.go.kr","https://youthcenter.go.kr:81",None]:
            x=row();x["source"]["url"]=u
            self.assertEqual(m.audit({"data":[x]})["counts"]["source_link_review"],1)
    def test_duplicate(self):
        with self.assertRaises(ValueError):m.audit({"data":[row(),row()]})
    def test_wrong_source(self):
        x=row();x["source"]["key"]="other"
        with self.assertRaises(ValueError):m.audit({"data":[x]})
if __name__=="__main__":unittest.main()
