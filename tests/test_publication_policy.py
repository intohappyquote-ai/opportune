import importlib.util
import unittest
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from copy import deepcopy

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('builder', ROOT/'scripts/build-unified-search.py')
b=importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)
feed_spec=importlib.util.spec_from_file_location('feed', ROOT/'scripts/build-kstartup-feed.py')
feed=importlib.util.module_from_spec(feed_spec)
feed_spec.loader.exec_module(feed)
REGISTRY=json.loads((ROOT/'schemas/source-reuse-registry.json').read_text(encoding='utf8'))
ROW={'id':'kstartup:123','title':'창업 지원','type':'startup','summary':'unreviewed body','provider':{'name':'공공기관','kind':'unknown','phone':'secret'},
'source':{'key':'kstartup','recordId':'123','url':'https://www.k-startup.go.kr/example','collectedAt':'2026-12-21T00:00:00Z','reuseStatus':'verified','licenseUrl':'https://www.data.go.kr/data/15125364/openapi.do'},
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
    def test_source_license_must_match_catalog(self):
        self.approve()
        for value in (None, '', 'https://www.data.go.kr/data/15143273/openapi.do'):
            with self.subTest(license=value):
                self.row['source']['licenseUrl']=value
                result=self.build()
                self.assertEqual((result['totalCount'],result['excludedCount']),(0,1))
        del self.row['source']['licenseUrl']
        self.assertEqual(self.build()['totalCount'],0)
    def test_registry_catalog_must_match(self):
        self.approve()
        self.registry['sources']['kstartup']['catalogUrl']='https://example.org/catalog'
        self.assertEqual(self.build()['totalCount'],0)
    def test_feed_only_promotes_schema_defined_reuse_states(self):
        self.approve()
        rows=[]
        for i,state in enumerate(('unverified','verified','restricted','pending',None,True)):
            row=deepcopy(self.row)
            row['source'].update(recordId=str(i),reuseStatus=state)
            row['id']='kstartup:'+str(i)
            rows.append(row)
        missing=deepcopy(self.row)
        missing['id']='kstartup:missing'
        missing['source']['recordId']='missing'
        del missing['source']['reuseStatus']
        rows.append(missing)
        original=deepcopy(rows)
        result,excluded=feed.build({'data':rows,'metadata':{'count':len(rows)}},self.registry)
        self.assertEqual([r['id'] for r in result['data']],['kstartup:0','kstartup:1'])
        self.assertEqual(result['excludedCount'],5)
        self.assertEqual(excluded,{'restricted':1,'invalid_reuse_status':4})
        self.assertTrue(all(r['source']['reuseStatus']=='verified' for r in result['data']))
        self.assertEqual(rows,original)
    def test_feed_invalid_state_only_fails(self):
        self.approve()
        for value in ('pending', None, True):
            with self.subTest(state=value):
                self.row['source']['reuseStatus']=value
                with self.assertRaises(ValueError):
                    feed.build({'data':[self.row],'metadata':{'count':1}},self.registry)
    def test_feed_cli_pending_deployment_never_writes_publication(self):
        self.approve()
        self.registry['sources']['kstartup']['deploymentStatus']='pending'
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            source,registry,out,report=(root/name for name in ('input.json','registry.json','publication.json','report.json'))
            source.write_text(json.dumps({'data':[self.row],'metadata':{'count':1}}),encoding='utf8')
            registry.write_text(json.dumps(self.registry),encoding='utf8')
            cmd=[sys.executable,str(ROOT/'scripts/build-kstartup-feed.py'),'--input',str(source),
                 '--registry',str(registry),'--output',str(out),'--report',str(report)]
            subprocess.run(cmd,capture_output=True,text=True,check=True)
            self.assertFalse(json.loads(report.read_text(encoding='utf8'))['published'])
            self.assertFalse(out.exists())
            report.unlink()
            blocked=subprocess.run(cmd+['--publish'],capture_output=True,text=True)
            self.assertNotEqual(blocked.returncode,0)
            self.assertFalse(out.exists())
            self.assertFalse(report.exists())
    def test_unified_cli_separate_deployment_gate_and_prior_output(self):
        self.approve()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            source,hybrid,registry,out=(root/name for name in ('input.json','hybrid.json','registry.json','publication/index.json'))
            source.write_text(json.dumps({'data':[self.row]}),encoding='utf8')
            hybrid.write_text(json.dumps(HYBRID),encoding='utf8')
            out.parent.mkdir()
            prior=b'prior reviewed output'
            out.write_bytes(prior)
            cmd=[sys.executable,str(ROOT/'scripts/build-unified-search.py'),'--input',str(source),
                 '--hybrid',str(hybrid),'--registry',str(registry),'--output',str(out)]
            for state in ('pending',None,True,'APPROVED'):
                with self.subTest(state=state):
                    self.registry['sources']['kstartup']['deploymentStatus']=state
                    registry.write_text(json.dumps(self.registry),encoding='utf8')
                    blocked=subprocess.run(cmd+['--publish'],capture_output=True,text=True)
                    self.assertNotEqual(blocked.returncode,0)
                    self.assertEqual(out.read_bytes(),prior)
                    self.assertNotIn('unreviewed body',blocked.stderr)
            self.registry['sources']['kstartup']['deploymentStatus']='approved'
            registry.write_text(json.dumps(self.registry),encoding='utf8')
            blocked=subprocess.run(cmd,capture_output=True,text=True)
            self.assertNotEqual(blocked.returncode,0)
            self.assertEqual(out.read_bytes(),prior)
            # Synthetic approved registry only. No real publication file.
            subprocess.run(cmd+['--publish'],capture_output=True,text=True,check=True)
            projected=json.loads(out.read_text(encoding='utf8'))
            self.assertEqual(projected['totalCount'],1)
            self.assertIsNone(projected['data'][0]['summary'])
            self.assertEqual(projected['mode'],'publication')
            approved=out.read_bytes()
            self.row['source']['reuseStatus']='restricted'
            source.write_text(json.dumps({'data':[self.row]}),encoding='utf8')
            self.assertNotEqual(subprocess.run(cmd+['--publish'],capture_output=True).returncode,0)
            self.assertEqual(out.read_bytes(),approved)
            self.assertEqual(list(out.parent.iterdir()),[out])

    def test_unified_cli_internal_experiment_still_available(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            source,hybrid,out=(root/name for name in ('input.json','hybrid.json','experiment/index.json'))
            source.write_text(json.dumps({'data':[self.row]}),encoding='utf8')
            hybrid.write_text(json.dumps(HYBRID),encoding='utf8')
            subprocess.run([sys.executable,str(ROOT/'scripts/build-unified-search.py'),'--input',str(source),
                            '--hybrid',str(hybrid),'--output',str(out)],capture_output=True,check=True)
            result=json.loads(out.read_text(encoding='utf8'))
            self.assertEqual(result['mode'],'internal')
            self.assertEqual(result['data'][0]['summary'],'unreviewed body')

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
