import importlib.util
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location(
    'semantic', Path(__file__).resolve().parents[1] / 'scripts/classify-semantic.py')
semantic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(semantic)

REV = 'a' * 40
TAX = {'version': 2, 'purpose': list(semantic.DESCRIPTIONS)}
CANDIDATES = [{'tag': t, 'similarity': 0.5} for t in list(semantic.DESCRIPTIONS)[:3]]

def data(*pairs):
    return {'totalCount': len(pairs), 'data': [{'id': key, 'title': title} for key, title in pairs]}

class CacheTests(unittest.TestCase):
    def setUp(self):
        self.factory = Mock()
        self.patch = patch.object(semantic, 'analyze', side_effect=lambda s, *_: CANDIDATES if s else [])
        self.analyze = self.patch.start()
        self.addCleanup(self.patch.stop)

    def run_cache(self, dataset, cache=None, limit=90, revision=REV, tax=TAX):
        return semantic.run(dataset, tax, self.factory, limit,
                            {} if cache is None else cache, revision)

    def test_identical_content_skips_model_load(self):
        d = data(('gov24:a', '장학금'))
        _, cache = self.run_cache(d)
        self.factory.reset_mock()
        self.analyze.reset_mock()
        result, _ = self.run_cache(d, cache)
        self.assertEqual(result['cacheHitCount'], 1)
        self.assertEqual(result['newlyAnalyzedCount'], 0)
        self.factory.assert_not_called()
        self.analyze.assert_not_called()

    def test_changed_new_deleted(self):
        _, cache = self.run_cache(data(('gov24:a', 'old'), ('gov24:b', 'same'), ('youth:c', 'deleted')))
        result, updated = self.run_cache(data(('gov24:a', 'new'), ('gov24:b', 'same'), ('youth:d', 'added')), cache)
        self.assertEqual((result['cacheHitCount'], result['newlyAnalyzedCount']), (1, 2))
        self.assertNotIn('youth:c', updated['entries'])

    def test_budget_progresses(self):
        d = data(('gov24:a', 'a'), ('gov24:b', 'b'), ('youth:c', 'c'))
        r, cache = self.run_cache(d, limit=1)
        self.assertEqual((r['totalCount'], r['pendingCount']), (1, 2))
        r, cache = self.run_cache(d, cache, limit=1)
        self.assertEqual((r['totalCount'], r['pendingCount']), (2, 1))
        r, _ = self.run_cache(d, cache, limit=1)
        self.assertEqual((r['totalCount'], r['pendingCount']), (3, 0))

    def test_model_revision_invalidates(self):
        d = data(('gov24:a', 'a'))
        _, cache = self.run_cache(d)
        r, _ = self.run_cache(d, cache, revision='b'*40)
        self.assertEqual(r['cacheHitCount'], 0)

    def test_taxonomy_invalidates(self):
        d = data(('gov24:a', 'a'))
        _, cache = self.run_cache(d)
        r, _ = self.run_cache(d, cache, tax={**TAX, 'version': 3})
        self.assertEqual(r['cacheHitCount'], 0)

    def test_corrupt_candidate_reanalyzed(self):
        d = data(('gov24:a', 'a'))
        _, cache = self.run_cache(d)
        cache['entries']['gov24:a']['purposeCandidates'] = [{'tag': 'bad', 'similarity': 1}]
        r, _ = self.run_cache(d, cache)
        self.assertEqual(r['newlyAnalyzedCount'], 1)

    def test_unpinned_cache_rejected(self):
        with self.assertRaises(ValueError):
            self.run_cache(data(('gov24:a', 'a')), revision=None)

    def test_no_raw_text_in_cache(self):
        _, cache = self.run_cache(data(('gov24:a', 'private input text')))
        self.assertNotIn('private input text', str(cache))

    def test_empty_text_does_not_load_model(self):
        r, _ = self.run_cache(data(('gov24:a', '')))
        self.assertEqual(r['data'][0]['purposeCandidates'], [])
        self.factory.assert_not_called()

    def test_duplicate_ids_rejected(self):
        with self.assertRaises(ValueError):
            self.run_cache(data(('gov24:a', 'a'), ('gov24:a', 'b')))

if __name__ == '__main__':
    unittest.main()
