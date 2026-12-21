import importlib.util
import json
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('cycle',ROOT/'scripts/run-classification-cycle.py')
runner=importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
TAX=json.loads((ROOT/'schemas/taxonomy-v2.json').read_text(encoding='utf8'))
def row(key,title):
    return {'id':key,'title':title,'source':{'key':key.split(':')[0]},
            'categories':[],'eligibility':{'text':None}}
def dataset(*rows):
    return {'totalCount':len(rows),'data':list(rows)}

class CycleTests(unittest.TestCase):
    def test_two_cycles_and_changed_record(self):
        candidates=[{'tag':tag,'similarity':0.5} for tag in ['academic','housing','employment']]
        factory=Mock()
        with patch.object(runner.semantic,'analyze',return_value=candidates):
            d=dataset(row('gov24:1','장학금'),row('gov24:2','월세'))
            s,c,h=runner.cycle(d,TAX,{},factory,1)
            self.assertEqual((s['newlyAnalyzedCount'],s['pendingCount']), (1,1))
            self.assertEqual(h['totalCount'],2)
            s,c,h=runner.cycle(d,TAX,c,factory,1)
            self.assertEqual((s['cacheHitCount'],s['pendingCount']), (1,0))
            factory.reset_mock()
            s,c,h=runner.cycle(d,TAX,c,factory,1)
            self.assertEqual((s['cacheHitCount'],s['newlyAnalyzedCount']), (2,0))
            factory.assert_not_called()
            changed=dataset(row('gov24:1','취업'),row('gov24:2','월세'))
            s,c,h=runner.cycle(changed,TAX,c,factory,1)
            self.assertEqual((s['cacheHitCount'],s['newlyAnalyzedCount']), (1,1))
    def test_no_ai_label_is_verified(self):
        d=dataset(row('gov24:1','장학금'))
        candidates=[{'tag':tag,'similarity':0.5} for tag in ['academic','housing','employment']]
        with patch.object(runner.semantic,'analyze',return_value=candidates):
            _,_,h=runner.cycle(d,TAX,{},Mock(),1)
        self.assertTrue(all(x['status'] in ['review','priority_candidate','evidence_candidate'] for x in h['data'][0]['purposeCandidates']))

if __name__=='__main__':
    unittest.main()
