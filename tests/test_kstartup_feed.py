import importlib.util
import json
import unittest
from copy import deepcopy
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('feed',ROOT/'scripts/build-kstartup-feed.py')
feed=importlib.util.module_from_spec(spec)
spec.loader.exec_module(feed)
REGISTRY=json.loads((ROOT/'schemas/source-reuse-registry.json').read_text(encoding='utf8'))
ROW={'id':'kstartup:123','title':'창업 지원','type':'startup','summary':'private original',
'provider':{'name':'공공기관'},'source':{'key':'kstartup','recordId':'123',
'url':'https://www.k-startup.go.kr/example','collectedAt':'2026-12-21T00:00:00Z',
'reuseStatus':'unverified','licenseUrl':'https://www.data.go.kr/data/15125364/openapi.do'},
'categories':['사업화'],'eligibility':{'text':'private eligibility'},
'application':{'status':'dated','start':'2026-12-01','end':'2026-12-31'},
'sourceDetails':{'contact':'private phone'}}

class FeedTests(unittest.TestCase):
    def setUp(self):
        self.doc={'metadata':{'count':1},'data':[deepcopy(ROW)]}
        self.registry=deepcopy(REGISTRY)
        self.registry['sources']['kstartup']['status']='approved_metadata'
    def test_projection_and_no_source_mutation(self):
        result,_=feed.build(self.doc,self.registry)
        self.assertEqual(result['mode'],'publication')
        self.assertEqual(result['totalCount'],1)
        self.assertNotIn('private',str(result))
        self.assertEqual(self.doc['data'][0]['source']['reuseStatus'],'unverified')
    def test_pending_registry_blocks(self):
        self.registry['sources']['kstartup']['status']='pending_field_review'
        with self.assertRaises(ValueError): feed.build(self.doc,self.registry)
    def test_empty_input_blocks(self):
        with self.assertRaises(ValueError): feed.build({'metadata':{'count':0},'data':[]},self.registry)
    def test_incomplete_input_blocks(self):
        self.doc['metadata']['count']=2
        with self.assertRaises(ValueError): feed.build(self.doc,self.registry)
    def test_duplicates_block(self):
        self.doc['data'].append(deepcopy(ROW))
        self.doc['metadata']['count']=2
        with self.assertRaises(ValueError): feed.build(self.doc,self.registry)
    def test_wrong_source_blocks(self):
        self.doc['data'][0]['source']['key']='youth'
        with self.assertRaises(ValueError): feed.build(self.doc,self.registry)
    def test_restricted_record_never_promoted(self):
        self.doc['data'][0]['source']['reuseStatus']='restricted'
        with self.assertRaises(ValueError): feed.build(self.doc,self.registry)
    def test_partial_exclusion_reported(self):
        row=deepcopy(ROW)
        row['id']='kstartup:456'
        row['source']['recordId']='456'
        row['source']['url']='https://other.example/'
        self.doc['data'].append(row)
        self.doc['metadata']['count']=2
        result,excluded=feed.build(self.doc,self.registry)
        self.assertEqual(result['totalCount'],1)
        self.assertEqual(result['excludedCount'],1)
        self.assertEqual(excluded,{'projection_failed':1})
    def test_wrong_license_blocks(self):
        self.doc['data'][0]['source']['licenseUrl']=None
        with self.assertRaises(ValueError): feed.build(self.doc,self.registry)

if __name__=='__main__':
    unittest.main()
