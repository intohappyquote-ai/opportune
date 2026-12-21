import importlib.util
import unittest
import json
from pathlib import Path
from copy import deepcopy

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('builder', ROOT/'scripts/build-unified-search.py')
b=importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)
REGISTRY=json.loads((ROOT/'schemas/source-reuse-registry.json').read_text(encoding='utf8'))
ROW={'id':'kstartup:123','title':'창업 지원','type':'startup','summary':'unreviewed body','provider':{'name':'공공기관','kind':'unknown','phone':'secret'},
'source':{'key':'kstartup','recordId':'123','url':'https://www.k-startup.go.kr/example','collectedAt':'2026-12-21T00:00:00Z','reuseStatus':'verified'},
'categories':['사업화'],'eligibility':{'text':'unreviewed eligibility','classification':{'private':'data'}},
'application':{'url':'https://other.example','status':'dated','start':'2026-12-01','end':'2026-12-31'},
'dates':{},'searchTerms':['private'],'sourceDetails':{'phone':'secret'}}
HYBRID={'data':[{'id':ROW['id'],'purposeCandidates':[{'tag':'startup'}],'supportCandidates':[],'targetCandidates':[]}]}

class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.registry=deepcopy(REGISTRY)
        self.registry['sources']['kstartup']['status']='pending_field_review'
        self.row=deepcopy(ROW)
    def build(self, publish=True):
        return b.build({'data':[self.row]},HYBRID,publish,self.registry)
    def approve(self):
        self.registry['sources']['kstartup']['status']='approved_metadata'
    def test_default_pending_blocks(self):
        self.assertEqual(self.build()['totalCount'],0)
    def test_verified_record_alone_not_enough(self):
        self.assertEqual(self.build()['excludedCount'],1)
    def test_registry_approval_alone_not_enough(self):
        self.approve()
        self.row['source']['reuseStatus']='unverified'
        self.assertEqual(self.build()['totalCount'],0)
    def test_approved_metadata_minimal(self):
        self.approve()
        result=self.build()['data'][0]
        self.assertEqual(result['type'],'startup')
        self.assertEqual(result['application']['end'],'2026-12-31')
        self.assertIsNone(result['eligibility']['text'])
        self.assertIsNone(result['summary'])
        self.assertEqual(result['purposeCandidates'],[])
        self.assertNotIn('secret',str(result))
        self.assertNotIn('sourceDetails',result)
        self.assertNotIn('private',str(result))
    def test_spoofed_link_blocked(self):
        self.approve()
        self.row['source']['url']='https://k-startup.go.kr.example.org/path'
        self.assertEqual(self.build()['totalCount'],0)
    def test_invalid_date_unknown(self):
        self.approve()
        self.row['application']['end']='2026-02-30'
        self.assertEqual(self.build()['data'][0]['application']['status'],'unknown')
    def test_unknown_source_blocked(self):
        self.approve()
        self.row['source']['key']='other'
        self.assertEqual(self.build()['totalCount'],0)
    def test_internal_preserved(self):
        self.assertEqual(self.build(False)['data'][0]['summary'],'unreviewed body')
    def test_missing_registry_fails(self):
        with self.assertRaises(ValueError):
            b.build({'data':[self.row]},HYBRID,True)

if __name__=='__main__':
    unittest.main()
