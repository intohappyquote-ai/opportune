"""Offline synthetic cases only; never fetch, publish or delete any source."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

find = load('find-duplicates')
groups = load('group-opportunities')

def row(source, ident, title='청년 창업 지원', provider='가상 기관', regions=None,
        start='2026-12-01', end='2026-12-31', kind='startup', status='dated'):
    return {
        'id': source + ':' + ident, 'title': title, 'type': kind,
        'provider': {'name': provider},
        'source': {'key': source, 'recordId': ident},
        'application': {'start': start, 'end': end, 'status': status},
        'eligibility': {'regions': regions, 'text': None},
    }

def doc(*rows):
    return {'totalCount': len(rows), 'data': list(rows)}

class DuplicateReviewTests(unittest.TestCase):
    def setUp(self):
        self.a = row('gov24', 'a', title='청년 창업 지원', regions=['부산', '울산'])
        self.b = row('kstartup', 'b', title='청년・창업 지원', regions=['부산', '울산'])
        self.d = doc(self.a, self.b)
        self.approval = [{'ids': ['gov24:a','kstartup:b'], 'reason': 'synthetic explicit review'}]

    def report(self, d=None):
        return find.discover(self.d if d is None else d)

    def pair(self):
        return self.report()['candidates'][0]

    def test_cross_source_only(self):
        d = doc(self.a, self.b, row('gov24','c'))
        r = self.report(d)
        self.assertEqual(r['candidatePairs'], 2)
        self.assertNotIn(['gov24:a','gov24:c'], [c['ids'] for c in r['candidates']])
        self.assertEqual(r['removedCount'], 0)

    def test_different_titles_not_candidates(self):
        self.b['title'] = '가상 주거비 지원'
        self.assertEqual(self.report()['candidatePairs'], 0)

    def test_punctuation_and_spacing_title(self):
        self.assertEqual(self.report()['candidatePairs'], 1)
        self.assertIn('normalized_title_equal', self.pair()['evidence'])

    def test_id_title_provider_alignment(self):
        self.b['provider']['name'] = '다른 가상 기관'
        r = self.report(doc(self.b, self.a))['candidates'][0]
        self.assertEqual(r['ids'], ['gov24:a', 'kstartup:b'])
        self.assertEqual(r['titles'], [self.a['title'], self.b['title']])
        self.assertEqual(r['providers'], [self.a['provider']['name'], self.b['provider']['name']])

    def test_input_order_invariant(self):
        c = row('youth', 'c')
        self.assertEqual(self.report(doc(self.a, self.b, c)), self.report(doc(c, self.b, self.a)))

    def test_region_order_and_duplicate_labels_not_conflict(self):
        self.b['eligibility']['regions'] = ['울산','부산','부산']
        p = self.pair()
        self.assertNotIn('region_different', p['conflicts'])
        self.assertIn('region_equal', p['evidence'])

    def test_distinct_region_conflict(self):
        self.b['eligibility']['regions'] = ['서울']
        self.assertIn('region_different', self.pair()['conflicts'])

    def test_missing_region_is_not_equality(self):
        self.b['eligibility']['regions'] = None
        p = self.pair()
        self.assertNotIn('region_equal', p['evidence'])
        self.assertNotIn('region_different', p['conflicts'])

    def test_period_and_provider_conflicts(self):
        self.b['application']['end'] = '2026-12-29'
        self.b['provider']['name'] = '다른 가상 기관'
        self.assertEqual(set(self.pair()['conflicts']), {'end_different','provider_different'})

    def test_type_conflict(self):
        self.b['type'] = 'job'
        self.assertIn('type_different', self.pair()['conflicts'])

    def test_application_status_conflict(self):
        self.b['application'].update(start=None, end=None, status='always')
        self.assertIn('application_status_different', self.pair()['conflicts'])

    def test_unknown_type_or_status_not_conflict(self):
        self.b['type'] = 'unknown'
        self.b['application'].update(start=None, end=None, status='unknown')
        p = self.pair()
        self.assertNotIn('type_different', p['conflicts'])
        self.assertNotIn('application_status_different', p['conflicts'])

    def test_duplicate_ids_rejected(self):
        with self.assertRaises(ValueError):
            self.report(doc(self.a, deepcopy(self.a)))

    def test_count_mismatch_rejected(self):
        self.d['totalCount'] = 3
        with self.assertRaises(ValueError):
            self.report()

    def test_no_approval_keeps_all_singletons(self):
        r = groups.group(self.d, self.report(), [])
        self.assertEqual((r['recordCount'], r['groupCount'], r['approvedPairs']), (2,2,0))

    def test_explicit_approval_retains_original_ids(self):
        original = deepcopy(self.d)
        r = groups.group(self.d, self.report(), self.approval)
        self.assertEqual(r['groups'][0]['memberIds'], ['gov24:a','kstartup:b'])
        self.assertEqual((r['recordCount'], r['groupCount'], r['approvedPairs']), (2,1,1))
        self.assertEqual(self.d, original)

    def test_approval_with_conflict_blocked(self):
        self.b['application']['end'] = '2026-12-30'
        with self.assertRaises(ValueError):
            groups.group(self.d, self.report(), self.approval)

    def test_stale_candidate_after_record_change_blocked(self):
        report = self.report()
        self.b['provider']['name'] = '다른 가상 기관'
        with self.assertRaises(ValueError):
            groups.group(self.d, report, self.approval)

    def test_stale_candidate_after_both_dates_change_blocked(self):
        report = self.report()
        self.a['application']['end'] = self.b['application']['end'] = '2027-01-02'
        with self.assertRaises(ValueError):
            groups.group(self.d, report, self.approval)

    def test_manually_removed_conflicts_blocked(self):
        self.b['provider']['name'] = '다른 가상 기관'
        report = self.report()
        report['candidates'][0]['conflicts'] = []
        report['pairsWithConflicts'] = 0
        with self.assertRaises(ValueError):
            groups.group(self.d, report, self.approval)

    def test_old_report_without_fingerprint_rejected(self):
        report = self.report()
        report.pop('inputFingerprint', None)
        with self.assertRaises(ValueError):
            groups.group(self.d, report, self.approval)

    def test_overlapping_approvals_blocked(self):
        c = row('youth','c')
        d = doc(self.a, self.b, c)
        approvals = self.approval + [{'ids':['gov24:a','youth:c'],'reason':'synthetic'}]
        with self.assertRaises(ValueError):
            groups.group(d, self.report(d), approvals)

    def test_malformed_approval_rejected(self):
        report = self.report()
        for approval in (None, {'ids': ['gov24:a', 'kstartup:b'], 'reason': 1},
                         {'ids': 'gov24:a,kstartup:b', 'reason': 'synthetic'}):
            with self.subTest(approval=approval), self.assertRaises(ValueError):
                groups.group(self.d, report, [approval])

    def test_cli_stale_preview_preserves_prior_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, report, approvals, output = (root / name for name in
                ('input.json', 'candidates.json', 'approvals.json', 'groups.json'))
            source.write_text(json.dumps(self.d), encoding='utf-8')
            subprocess.run([sys.executable, str(ROOT / 'scripts/find-duplicates.py'),
                            '--input', str(source), '--output', str(report)],
                           check=True, capture_output=True)
            approvals.write_text(json.dumps(self.approval), encoding='utf-8')
            cmd = [sys.executable, str(ROOT / 'scripts/group-opportunities.py'),
                   '--input', str(source), '--candidates', str(report),
                   '--approvals', str(approvals), '--output', str(output)]
            subprocess.run(cmd, check=True, capture_output=True)
            prior = output.read_bytes()
            self.b['provider']['name'] = '다른 가상 기관'
            source.write_text(json.dumps(self.d), encoding='utf-8')
            blocked = subprocess.run(cmd, capture_output=True)
            self.assertNotEqual(blocked.returncode, 0)
            self.assertEqual(output.read_bytes(), prior)

    def test_count_summary_tampering_blocked(self):
        report = self.report()
        report['candidatePairs'] = 0
        with self.assertRaises(ValueError):
            groups.group(self.d, report, self.approval)

if __name__ == '__main__':
    unittest.main()
