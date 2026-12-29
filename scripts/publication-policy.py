"""Fail-closed public metadata projection. Never publish raw payloads."""
import re
from datetime import date
from urllib.parse import urlsplit

KSTARTUP_CATALOG = 'https://www.data.go.kr/data/15125364/openapi.do'

def official_link(value):
    if not isinstance(value, str) or any(c.isspace() for c in value):
        return None
    try:
        u = urlsplit(value)
        host = u.hostname or ''
        if (u.scheme == 'https' and (host == 'k-startup.go.kr' or host.endswith('.k-startup.go.kr'))
                and not u.username and not u.password and u.port in (None, 443)):
            return value
    except ValueError:
        pass
    return None

def short_text(value, max_length=240):
    if not isinstance(value, str):
        return None
    value = value.strip()
    if not value or len(value) > max_length or '<' in value or '>' in value:
        return None
    return value

def valid_day(value):
    try:
        return date.fromisoformat(value).isoformat() if re.fullmatch(r'\d{4}-\d{2}-\d{2}', value) else None
    except (ValueError, TypeError):
        return None

def project_kstartup(row):
    """Proposed factual metadata only; no eligibility or AI label claims."""
    src = row['source']
    ident = src['recordId']
    if not isinstance(ident, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', ident):
        return None
    if row['id'] != 'kstartup:'+ident or src['key'] != 'kstartup':
        return None
    title = short_text(row.get('title'))
    link = official_link(src.get('url'))
    if not title or not link:
        return None
    provider = short_text(row.get('provider', {}).get('name'), 120)
    app = row.get('application', {})
    start, end = valid_day(app.get('start')), valid_day(app.get('end'))
    valid = app.get('status') == 'dated' and start and end and start <= end
    categories = [v for x in row.get('categories', []) if (v := short_text(x, 80))]
    return {
        'id': row['id'], 'title': title, 'type': 'startup', 'summary': None,
        'provider': {'name': provider or '기관 확인 필요', 'kind': 'unknown'},
        'source': {'key':'kstartup', 'recordId':ident, 'url':link,
                   'collectedAt':src['collectedAt'], 'reuseStatus':'verified',
                   'licenseUrl':KSTARTUP_CATALOG},
        'categories': categories, 'purposeCandidates': [], 'supportCandidates': [],
        'targetCandidates': [], 'eligibility': {'text':None,'age':None,'regions':None,'classification':None},
        'application': {'url':link,'periodText':None,'start':start if valid else None,
                        'end':end if valid else None,'status':'dated' if valid else 'unknown'},
        'dates': {'registered':None,'modified':None}, 'searchTerms': []
    }

def public_record(row, registry):
    if registry.get('schemaVersion') != 1:
        raise ValueError('Unknown reuse registry version')
    src = row['source']
    policy = registry.get('sources', {}).get(src['key'], {})
    if policy.get('status') != 'approved_metadata' or src.get('reuseStatus') != 'verified':
        return None
    # Unknown source or unimplemented projection is never publishable.
    # A projection must not silently replace missing or conflicting source evidence.
    if (src['key'] == 'kstartup'
            and policy.get('catalogUrl') == KSTARTUP_CATALOG
            and src.get('licenseUrl') == KSTARTUP_CATALOG):
        return project_kstartup(row)
    return None
