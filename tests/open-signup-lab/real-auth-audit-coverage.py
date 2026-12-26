"""Read only synthetic account data through local Auth admin API, never output response or tokens."""
import base64
import hashlib
import hmac
import json
import os
import time
from urllib.request import Request,urlopen
def b64(x):
    return base64.urlsafe_b64encode(x).decode().rstrip("=")
header=b64(json.dumps({"alg":"HS256","typ":"JWT"}).encode())
payload=b64(json.dumps({"role":"service_role","aud":"authenticated","exp":int(time.time())+120}).encode())
unsigned=header+"."+payload
token=unsigned+"."+b64(hmac.new(os.environ["FIXTURE_JWT_SECRET"].encode(),unsigned.encode(),hashlib.sha256).digest())
base="http://opportune-real-auth-engine:9999"
def get(path):
    with urlopen(Request(base+path,headers={"Authorization":"Bearer "+token}),timeout=5) as r:
        if r.status!=200:
            raise AssertionError("admin read status")
        return json.load(r)
data=get("/admin/users")
users=data.get("users",[])
assert len(users)==2,"expected two synthetic accounts"
b=next(u for u in users if u["email"]=="fixture-b@example.com")
target=get("/admin/users/"+b["id"])
assert target["id"]==b["id"] and target["email"]=="fixture-b@example.com","admin read did not retrieve fixture"
print("PASS: local Auth admin list and single-account GET returned synthetic data")
