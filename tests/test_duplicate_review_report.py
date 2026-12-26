import importlib.util, unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location('report',Path(__file__).resolve().parents[1]/'scripts/duplicate-review-report.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ReviewReportTests(unittest.TestCase):
    def test_queue(self):
        c={'ids':['a','b'],'titles':['같은 공고','같은 공고'],'providers':['기관','기관'],'evidence':['normalized_title_equal'],'conflicts':[]}
        self.assertEqual(list(m.review_rows({'candidates':[c]}))[0][-1],'review_required')
        c['conflicts']=['end_different']
        self.assertEqual(list(m.review_rows({'candidates':[c]}))[0][-1],'conflict')
    def test_formula(self):
        for x in ['=1',' +1','@x','-1','\tfoo']:
            self.assertTrue(m.safe_cell(x).startswith("'"))
        self.assertEqual(m.safe_cell('창업 지원'),'창업 지원')
if __name__=='__main__':unittest.main()
