"""Review preview correctness and separation from production packaging."""
from html.parser import HTMLParser
from pathlib import Path
import ast
import hashlib
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from render_preview import ROOT,SOURCES,render,render_markdown

class Inspection(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags=[]
        self.attrs=[]
        self.text=[]
        self.ids=[]
    def handle_starttag(self,tag,attrs):
        self.tags.append(tag)
        self.attrs.extend(attrs)
        self.ids.extend(v for k,v in attrs if k=="id")
    def handle_data(self,data):
        self.text.append(data)

class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.html=render()
        self.parser=Inspection()
        self.parser.feed(self.html)
    def test_documents_and_navigation(self):
        self.assertIn("출시 전 검토용 초안",self.html)
        self.assertIn(("lang","ko"),self.parser.attrs)
        self.assertIn(("href","#terms"),self.parser.attrs)
        self.assertIn(("href","#privacy"),self.parser.attrs)
        self.assertEqual(len(self.parser.ids),len(set(self.parser.ids)))
        self.assertEqual(self.parser.tags.count("article"),2)
    def test_original_content_and_digest(self):
        text="\n".join(self.parser.text)
        for key,title,relative in SOURCES:
            raw=(ROOT/relative).read_bytes()
            self.assertIn(hashlib.sha256(raw).hexdigest(),text)
            for line in raw.decode("utf-8").splitlines():
                if not line.strip():
                    continue
                if line.startswith("|"):
                    for cell in line.strip().strip("|").split("|"):
                        cell=cell.strip()
                        if cell and "-" in cell and set(cell)<=set("-: "):
                            continue
                        self.assertIn(cell,text)
                else:
                    for prefix in ("## ","# ","> "):
                        if line.startswith(prefix):
                            line=line[len(prefix):]
                            break
                    self.assertIn(line,text)
    def test_no_remote_assets_or_actions(self):
        self.assertFalse(set(self.parser.tags)&{"script","form","input","button","iframe","img","link","object","embed"})
        for key,value in self.parser.attrs:
            if key=="href":
                self.assertTrue(value.startswith("#"))
            self.assertFalse(key.startswith("on"))
            self.assertNotIn(key,{"src","action","srcset"})
        self.assertIn("default-src 'none'",self.html)
        self.assertIn("noindex,nofollow",self.html)
    def test_escape_untrusted_markdown(self):
        value=render_markdown('# <script>alert(1)</script>\n<a href="https://example.invalid">x</a>\n','x')
        parser=Inspection()
        parser.feed(value)
        self.assertNotIn("script",parser.tags)
        self.assertNotIn("a",parser.tags)
        self.assertIn("<script>alert(1)</script>","".join(parser.text))
    def test_table_semantics(self):
        self.assertIn("table",self.parser.tags)
        self.assertIn(("scope","col"),self.parser.attrs)
        self.assertIn(("role","region"),self.parser.attrs)
    def test_local_output_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            output=Path(d)/"preview.html"
            cmd=[sys.executable,str(Path(__file__).with_name("render_preview.py")),"--output",str(output)]
            subprocess.run(cmd,check=True,capture_output=True)
            self.assertEqual(output.read_text(encoding="utf-8"),self.html)
            result=subprocess.run(cmd,capture_output=True)
            self.assertNotEqual(result.returncode,0)
            self.assertEqual(output.read_text(encoding="utf-8"),self.html)
    def test_preview_outside_static_package(self):
        tree=ast.parse((ROOT/"scripts/package-static-site.py").read_text(encoding="utf-8"))
        files=None
        for node in tree.body:
            if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="FILES" for t in node.targets):
                files=ast.literal_eval(node.value)
        self.assertIsInstance(files,list)
        self.assertFalse(any(p.startswith(("tests/legal-preview/","docs/")) for p in files))
        self.assertFalse(any("legal-preview" in p for p in files))

if __name__=="__main__":
    unittest.main(verbosity=2)
