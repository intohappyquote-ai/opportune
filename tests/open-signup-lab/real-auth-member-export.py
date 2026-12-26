"""Own-app-data export via real local Auth and PostgREST. Never print exported data or tokens."""
import json
from urllib.request import Request,urlopen
from urllib.error import HTTPError
AUTH="http://opportune-real-auth-engine:9999"
REST="http://opportune-real-auth-rest:3000"
def call(base,path,body,token=None):
    headers={"Content-Type":"application/json"}
    if token: headers["Authorization"]="Bearer "+token
    try:
        with urlopen(Request(base+path,data=json.dumps(body).encode(),headers=headers),timeout=5) as r:
            return r.status,json.load(r)
    except HTTPError as e:
        return e.code,json.load(e)
def login(label):
    status,data=call(AUTH,"/token?grant_type=password",{"email":label+"@example.com","password":"Fixture-only-Strong-password-123!"})
    assert status==200,"fixture login"
    return data["user"]["id"],data["access_token"]
def export(token,body=None):
    return call(REST,"/rpc/fixture_export_own_app_data",{} if body is None else body,token)
b,tb=login("fixture-b")
c,tc=login("fixture-a")
assert b!=c,"distinct members"
for uid,token,saved,age in ((b,tb,"b-only",30),(c,tc,"c-only",25)):
    assert call(REST,"/rpc/fixture_policy_current",{},token)==(200,False),"policy stale precondition"
    status,data=export(token)
    assert status==200,"own export HTTP "+str(status)
    assert set(data)=={"scope","account_id","as_of","saved_opportunities","profile"},"strict output scope"
    assert data["account_id"]==uid and data["scope"]=="own-app-data-v1","own scope"
    assert len(data["saved_opportunities"])==1,"one own saved record"
    row=data["saved_opportunities"][0]
    assert set(row)=={"opportunity_id","created_at"} and row["opportunity_id"]==saved,"own saved data"
    assert set(data["profile"])=={"age","gender","income","province","district","traits","interests","seen_through"},"explicit profile fields"
    assert data["profile"]["age"]==age,"own profile"
assert export(None)[0] in (401,403,404),"anonymous denied"
h,p,s=tb.split(".")
forged=h+"."+p+"."+("A" if s[0]!="A" else "B")+s[1:]
assert export(forged)[0]==401,"forged JWT denied"
assert export(tb,{"user_id":c})[0] in (400,404),"caller-selected subject not accepted"
print("PASS: actual JWT own-data export with stale policy; strict fields, no cross-account, anonymous or forged-token access")
