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
if phase == "seed":
    status, data = call("/signup", MEMBER)
    # Signup may return a user or a session depending on the server contract.
    # Always prove actual login; do not treat a nominal success response as account creation.
    def diagnostic(status, data):
        code = data.get("error_code", data.get("code", "none"))
        code = str(code)
        if not code.isascii() or not all(c.isalnum() or c in "_-" for c in code) or len(code) > 64:
            code = "redacted"
        return f"HTTP {status}, code={code}"
    require(status in (200, 201), "fixture signup failed: " + diagnostic(status, data))
    status, data = call("/token?grant_type=password", MEMBER)
    require(status == 200 and bool(data.get("access_token")), "seed login failed: " + diagnostic(status, data))
    print("PASS: real engine created one synthetic account before disabling signup")
elif phase == "blocked":
    status, data = call("/signup", NEW)
    require(400 <= status < 500 and data.get("error_code") == "signup_disabled", "new signup must be rejected with signup_disabled")
    print("PASS: direct Auth signup rejected while signup disabled")
    status, data = call("/token?grant_type=password", NEW)
    require(400 <= status < 500 and not data.get("access_token"), "unknown account must not get a session")
    status, data = call("/token?grant_type=password", MEMBER)
    require(status == 200 and bool(data.get("access_token")) and bool(data.get("refresh_token")), "existing account login must work")
    access, refresh = data["access_token"], data["refresh_token"]
    status, data = call("/user", token=access)
    require(status == 200 and data.get("email") == MEMBER["email"], "existing identity must be returned")
    status, data = call("/token?grant_type=refresh_token", {"refresh_token": refresh})
    require(status == 200 and bool(data.get("access_token")), "existing account refresh must work")
    print("PASS: unknown account denied; existing account login, identity and refresh preserved")
elif phase in ("hook-denied", "hook-missing"):
    # No server-side age proof provider exists yet. Client assertions cannot qualify.
    for metadata in ({}, {"age": 13, "age_verified": False},
                     {"age": 18, "age_verified": True, "eligible": True},
                     {"app_metadata": {"age_verified": True}, "provider": "google"}):
        status, data = call("/signup", {**NEW, "data": metadata})
        if phase == "hook-denied":
            require(status == 403 and
                    (data.get("msg") == "Fixture: verified age evidence unavailable" or
                     data.get("message") == "Fixture: verified age evidence unavailable"),
                    f"expected hook rejection, received HTTP {status}")
        else:
            require(500 <= status < 600, f"missing hook must fail closed, received HTTP {status}")
        require(not data.get("access_token") and not data.get("refresh_token"),
                "unverified identity must not obtain tokens")
    status, data = call("/token?grant_type=password", MEMBER)
    require(status == 200 and bool(data.get("access_token")),
            "preexisting account must still log in")
    print("PASS: four unverified metadata variants blocked; existing account login preserved:", phase)
else:
    raise ValueError("unknown fixture phase")
