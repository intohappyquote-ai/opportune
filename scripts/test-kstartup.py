import json, os, sys
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen, Request
from urllib.error import HTTPError, URLError
from datetime import datetime, timezone

URL = 'https://apis.data.go.kr/B552735/kisedKstartupService02/getAnnouncementInformation02'

def parse(payload):
    if not isinstance(payload, dict):
        raise ValueError('Expected JSON object')
    rows = payload.get('data')
    if isinstance(rows, dict):
        rows = rows.get('item')
    if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) and r.get('biz_pbanc_nm') for r in rows):
        raise ValueError('No valid announcement records')
    if len(rows) > 10 or int(payload.get('currentCount', len(rows))) != len(rows):
        raise ValueError('Unexpected record count')
    return rows

def main():
    key = os.environ.get('DATA_GO_KR_API_KEY', '').strip()
    if not key:
        sys.exit('Missing DATA_GO_KR_API_KEY')
    params = urlencode({'serviceKey': key, 'page': 1, 'perPage': 10, 'returnType': 'json'})
    try:
        with urlopen(Request(URL + '?' + params, headers={'Accept':'application/json'}), timeout=60) as response:
            payload = json.load(response)
        rows = parse(payload)
    except HTTPError as e:
        sys.exit(f'API HTTP error: {e.code}')
    except (URLError, TimeoutError, ValueError, TypeError):
        sys.exit('API connection or response validation failed; request URL omitted for security')
    # Never persist credentials, even if echoed in an unexpected response field.
    raw = json.dumps(payload, ensure_ascii=False, indent=2)
    from urllib.parse import quote, quote_plus
    if any(s in raw for s in {key, quote(key, safe=''), quote_plus(key)}):
        sys.exit('Credential detected in response; refusing to save')
    out = Path('kstartup-test-output'); out.mkdir(exist_ok=True)
    (out/'response.json').write_text(raw, encoding='utf-8')
    report = {'collectedAt':datetime.now(timezone.utc).isoformat(), 'received':len(rows), 'totalCount':payload.get('totalCount'), 'matchCount':payload.get('matchCount'), 'fields':sorted(set().union(*(r.keys() for r in rows)))}
    (out/'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Validated {len(rows)} announcements')

if __name__ == '__main__':
    main()
