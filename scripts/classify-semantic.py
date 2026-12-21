import argparse,hashlib,json,math,os,re,tempfile
from pathlib import Path
MODEL='sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'
DESCRIPTIONS={'employment':'채용 취업 일자리 인턴 실무 경험 구직 지원','startup':'창업 사업화 스타트업 사업 성장 지원','education':'교육 강의 직업훈련 자격증 역량 개발','academic':'장학금 학비 학자금 학업 연구 지원','housing':'주거 임대주택 월세 전세 주택 지원','finance':'자산 형성 대출 융자 채무 금융 지원','living':'생활비 교통비 에너지 일상생활 지원','health':'의료 치료 건강검진 심리 상담','culture':'문화 예술 여행 관광 체육 여가','participation':'공모전 봉사 대외활동 참여 경험','welfare':'돌봄 육아 가족 사회복지 지원','agriculture':'농업 어업 축산 영농 귀농 지원'}
def document(r):
 d=r.get('sourceDetails') or {}; parts=[r.get('title'),r.get('summary')]+[d.get(k) for k in ('지원내용','support_ctnt','plcySprtCn')];return ' '.join(x.strip() for x in parts if isinstance(x,str) and x.strip())
def rank(scores,tags):
 return [{'tag':tags[i],'similarity':round(float(scores[i]),5)} for i in sorted(range(len(tags)),key=lambda i:(-scores[i],tags[i]))[:3]]

# Increment when the input preparation or ranking algorithm changes.
ALGORITHM_VERSION = 1

def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':')).encode('utf-8')).hexdigest()

def signature(tax, revision):
    return digest({'model': MODEL, 'revision': revision, 'algorithm': ALGORITHM_VERSION,
                   'taxonomy': tax, 'descriptions': DESCRIPTIONS})

def valid_candidates(value):
    if not isinstance(value, list) or len(value) not in (0, 3):
        return False
    tags = set()
    for item in value:
        if not isinstance(item, dict) or set(item) != {'tag', 'similarity'}:
            return False
        tag, score = item['tag'], item['similarity']
        if not isinstance(tag, str) or tag not in DESCRIPTIONS or tag in tags:
            return False
        if type(score) not in (int, float) or not math.isfinite(score) or not -1 <= score <= 1:
            return False
        tags.add(tag)
    return True

def analyze(text, model, labels, tags):
    if not text:
        return []
    chunks = [text[i:i+350] for i in range(0, min(len(text), 2100), 350)]
    vectors = model.encode(chunks, normalize_embeddings=True)
    return rank((vectors @ labels.T).mean(axis=0), tags)

def run(data, tax, model, limit, cache=None, revision=None):
    """Return all valid cached results plus at most limit new analyses.
    model is a lazy factory; no model load is needed for a fully cached run.
    """
    if limit < 1:
        raise ValueError('limit must be positive')
    if cache is not None and not re.fullmatch(r'[0-9a-f]{40}', revision or ''):
        raise ValueError('Persistent cache requires an immutable model revision')
    rows = data['data']
    ids = [r['id'] for r in rows]
    if len(ids) != len(set(ids)) or len(ids) != data.get('totalCount', len(ids)):
        raise ValueError('Invalid dataset identity')
    if not set(DESCRIPTIONS) <= set(tax['purpose']):
        raise ValueError('Taxonomy mismatch')
    sig = signature(tax, revision)
    old = cache.get('entries', {}) if isinstance(cache, dict) and cache.get('signature') == sig else {}
    if not isinstance(old, dict):
        old = {}
    entries, groups = {}, {}
    for r in rows:
        key = r['id']
        s = document(r)
        fp = digest(s)
        hit = old.get(key)
        if (isinstance(hit, dict) and hit.get('fingerprint') == fp
                and valid_candidates(hit.get('purposeCandidates'))
                and bool(hit['purposeCandidates']) == bool(s)):
            entries[key] = hit
        else:
            groups.setdefault(key.split(':', 1)[0], []).append((key, s, fp))
    reused = len(entries)
    # Stable source-stratified queue; deleted or changed entries are not retained.
    import random
    rng = random.Random(42)
    for g in groups.values():
        g.sort(key=lambda item: item[0])
        rng.shuffle(g)
    tags = list(DESCRIPTIONS)
    instance = labels = None
    analyzed = 0
    while analyzed < limit and any(groups.values()):
        for k in sorted(groups):
            if not groups[k] or analyzed >= limit:
                continue
            key, s, fp = groups[k].pop()
            if s and instance is None:
                instance = model()
                labels = instance.encode(list(DESCRIPTIONS.values()), normalize_embeddings=True)
            candidates = analyze(s, instance, labels, tags)
            if not valid_candidates(candidates):
                raise ValueError('Invalid model output')
            entries[key] = {'fingerprint': fp, 'purposeCandidates': candidates}
            analyzed += 1
    out = [{'id': key, 'purposeCandidates': entries[key]['purposeCandidates']}
           for key in ids if key in entries]
    result = {'model': MODEL, 'modelRevision': revision, 'taxonomyVersion': tax['version'],
              'totalCount': len(out), 'newlyAnalyzedCount': analyzed,
              'cacheHitCount': reused, 'pendingCount': len(rows)-len(out),
              'scoreMeaning': 'cosine similarity, not probability or verified classification',
              'data': out}
    return result, {'signature': sig, 'entries': entries}

def write_json(dest, value):
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf8', dir=dest.parent, delete=False) as f:
        json.dump(value, f, ensure_ascii=False)
        tmp = f.name
    os.replace(tmp, dest)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', default='normalized/merged.json')
    p.add_argument('--taxonomy', default='schemas/taxonomy-v2.json')
    p.add_argument('--output', default='semantic-preview.json')
    p.add_argument('--limit', type=int, default=90, help='Maximum new records per run')
    p.add_argument('--cache', help='Local private cache path; do not publish or commit')
    p.add_argument('--model-revision', help='Immutable 40-character model commit SHA')
    a = p.parse_args()
    if a.cache and not re.fullmatch(r'[0-9a-f]{40}', a.model_revision or ''):
        p.error('--cache requires --model-revision with an immutable commit SHA')
    if a.cache and Path(a.cache).resolve() == Path(a.output).resolve():
        p.error('Cache and output paths must differ')
    cache = None
    if a.cache:
        cache = {}
        if Path(a.cache).exists():
            cache = json.loads(Path(a.cache).read_text(encoding='utf8'))
    def factory():
        from sentence_transformers import SentenceTransformer
        return SentenceTransformer(MODEL, revision=a.model_revision, device='cpu')
    result, updated = run(json.loads(Path(a.input).read_text(encoding='utf8')),
                          json.loads(Path(a.taxonomy).read_text(encoding='utf8')),
                          factory, a.limit, cache, a.model_revision)
    write_json(a.output, result)
    if a.cache:
        write_json(a.cache, updated)
    print('Analyzed', result['newlyAnalyzedCount'], 'reused', result['cacheHitCount'],
          'pending', result['pendingCount'])

if __name__ == '__main__':
    main()
