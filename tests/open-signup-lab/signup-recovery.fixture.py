"""Exercise a real disposable GoTrue service. Do not print tokens or user bodies."""
import json
from http.client import RemoteDisconnected
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from os import environ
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

    status, user = call("/user", token=data["access_token"])
    require(status == 200 and user.get("email") == who["email"], "identity not verified")
    if who is NEW:
        require(user.get("id") == environ["EXPECTED_FIXTURE_ID"], "unexpected account after reconnect")

if phase == "fail":
    status, data = call("/signup", NEW)
    require(500 <= status < 600 and not data.get("access_token"), "expected transaction failure")
elif phase == "lost":
    # Only the loopback proxy sees the successful upstream response.
    # Its client receives EOF before any status line or session data.
    committed = []
    class DropReply(BaseHTTPRequestHandler):
        def do_POST(self):
            require(self.path == "/signup", "unexpected fixture request")
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            require(payload == NEW, "fixture mismatch")
            status, _ = call("/signup", payload)
            committed.append(status)
            self.close_connection = True

    with HTTPServer(("127.0.0.1", 0), DropReply) as server:
        worker = Thread(target=server.handle_request, daemon=True)
        worker.start()
        req = Request("http://127.0.0.1:%d/signup" % server.server_port,
                      data=json.dumps(NEW).encode(), headers={"Content-Type": "application/json"})
        try:
            with urlopen(req, timeout=12):
                raise AssertionError("unexpected client response")
        except RemoteDisconnected:
            pass
        worker.join(5)
        require(committed in ([200], [201]), "expected one upstream commit")
    print("PASS: upstream signup succeeded, client disconnected before response")
    sys.exit(0)
elif phase in ("reconnect", "after"):
    # New process, no access to the original signup response. Do not replay signup.
    login(NEW)
    print("PASS: fresh login and server identity match without signup replay", phase)
else:
    raise ValueError("unexpected phase")
login(MEMBER)
print("PASS: existing login preserved", phase)
