"""Exercise a real disposable GoTrue service. Do not print tokens or user bodies."""
import json
import sys
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

BASE = "http://opportune-real-auth-engine:9999"
MEMBER = {"email": "existing-fixture@example.com", "password": "Fixture-only-Long-Password-123!"}
NEW = {"email": "new-fixture@example.com", "password": "Fixture-only-Long-Password-456!"}

def call(path, body=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, headers=headers)
    try:
        with urlopen(req, timeout=5) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else {}
    except HTTPError as error:
        raw = error.read()
        return error.code, json.loads(raw) if raw else {}

def require(ok, label):
    if not ok:
        raise AssertionError(label)

for _ in range(60):
    try:
        status, _ = call("/health")
        if status == 200:
            break
    except (URLError, TimeoutError):
        pass
    time.sleep(1)
else:
    raise RuntimeError("local Auth engine did not become healthy")

phase = sys.argv[1]
def login(who):
    status, data = call("/token?grant_type=password", who)
    require(status == 200 and bool(data.get("access_token")), "fixture login failed")

if phase in ("fail", "retry"):
    status, data = call("/signup", NEW)
    if phase == "fail":
        require(500 <= status < 600 and not data.get("access_token"), "expected transaction failure")
    else:
        require(status in (200, 201), "retry failed")
        login(NEW)
elif phase == "after":
    login(NEW)
else:
    raise ValueError("unexpected phase")
login(MEMBER)
print("PASS: existing login preserved", phase)
