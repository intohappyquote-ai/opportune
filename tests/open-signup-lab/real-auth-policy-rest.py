"""Real Auth JWT -> PostgREST -> existing RLS plus held policy. Synthetic identities only."""
import json
import sys
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
AUTH = "http://opportune-real-auth-engine:9999"
REST = "http://opportune-real-auth-rest:3000"
def call(base,path,body=None,token=None,method=None):
    headers={"Content-Type":"application/json","Prefer":"return=representation"}
    if token: headers["Authorization"]="Bearer "+token
    req=Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers=headers,method=method)
    try:
        with urlopen(req,timeout=5) as r:
            raw=r.read()
            return r.status,json.loads(raw) if raw else None
    except HTTPError as e:
        raw=e.read()
        return e.code,json.loads(raw) if raw else None
def expect(ok,label):
    if not ok: raise AssertionError(label)
def member(label):
    status,data=call(AUTH,"/signup",{"email":label+"@example.com","password":"Fixture-only-Strong-password-123!"})
    expect(status in (200,201),"Auth signup HTTP "+str(status))
    status,data=call(AUTH,"/token?grant_type=password",{"email":label+"@example.com","password":"Fixture-only-Strong-password-123!"})
    expect(status==200 and bool(data.get("access_token")),"Auth login HTTP "+str(status))
    return data["user"]["id"],data["access_token"]
for _ in range(60):
    try:
        status,_=call(REST,"/")
        if status==200: break
    except (URLError,TimeoutError): pass
    time.sleep(1)
else: raise RuntimeError("PostgREST not ready")
def login(label):
    status,data=call(AUTH,"/token?grant_type=password",{"email":label+"@example.com","password":"Fixture-only-Strong-password-123!"})
    expect(status==200 and bool(data.get("access_token")),"existing account login HTTP "+str(status))
    return data["user"]["id"],data["access_token"]
def rotation():
    a,ta=login("fixture-a")
    b,tb=login("fixture-b")
    def rpc(name,token,body):
        return call(REST,"/rpc/"+name,body,token)
    old={"v":"fixture-v1","t":"a"*64,"n":"b"*64,"accept_terms":True,"ack_notice":True}
    new={**old,"v":"fixture-v2","t":"c"*64}
    expect(rpc("fixture_policy_current",ta,{})==(200,False),"A stale receipt")
    expect(rpc("fixture_policy_current",tb,{})==(200,False),"B stale receipt")
    status,data=call(REST,"/saved_opportunities",None,ta)
    expect(status==200 and len(data)==1 and data[0]["opportunity_id"]=="a-only","old saves readable")
    status,data=call(REST,"/account_interests",None,ta)
    expect(status==200 and len(data)==1 and data[0]["age"]==21,"old profile readable")
    expect(call(REST,"/saved_opportunities",{"opportunity_id":"stale"},ta)[0]==403,"stale save blocked")
    expect(call(REST,"/account_interests?user_id=eq."+a,{"age":22},ta,"PATCH")==(200,[]),"stale update blocked")
    expect(rpc("fixture_accept_policy",ta,old)==(200,False),"old receipt cannot renew")
    status,data=call(REST,"/saved_opportunities?opportunity_id=eq.a-only",None,ta,"DELETE")
    expect(status==200 and len(data)==1,"own saved deletion preserved")
    status,data=call(REST,"/account_interests?user_id=eq."+a,None,ta,"DELETE")
    expect(status==200 and len(data)==1,"own profile deletion preserved")
    expect(call(REST,"/saved_opportunities",None,ta)==(200,[]),"own saves removed")
    expect(call(REST,"/account_interests",None,ta)==(200,[]),"own profile removed")
    expect(call(REST,"/account_interests",{"interests":["housing"]},ta)[0]==403,"recreate blocked until acknowledgement")
    expect(rpc("fixture_accept_policy",ta,new)==(200,True),"new receipt")
    expect(rpc("fixture_policy_current",ta,{})==(200,True),"A ready after new receipt")
    expect(rpc("fixture_policy_current",tb,{})==(200,False),"B remains stale")
    expect(call(REST,"/saved_opportunities",{"opportunity_id":"renewed"},ta)[0]==201,"A new save after acknowledgement")
    expect(call(REST,"/account_interests",{"interests":["education"],"age":22},ta)[0]==201,"A profile after acknowledgement")
    expect(call(REST,"/saved_opportunities",{"opportunity_id":"blocked-b"},tb)[0]==403,"B still blocked")
    expect(call(REST,"/saved_opportunities",None,tb)==(200,[]),"B cannot read renewed A save")
    print("PASS: rotated policy blocks stale writes, preserves own reads/deletes, rejects old receipt, and restores only reaccepted account")
if len(sys.argv)>1:
    expect(sys.argv[1:]==["rotation"],"unknown phase")
    rotation()
    sys.exit(0)
a,ta=member("fixture-a")
b,tb=member("fixture-b")
def rpc(name,token,body):
    return call(REST,"/rpc/"+name,body,token)
policy={"v":"fixture-v1","t":"a"*64,"n":"b"*64,"accept_terms":True,"ack_notice":True}
expect(rpc("fixture_policy_current",ta,{})==(200,False),"A initial policy")
expect(rpc("fixture_policy_current",tb,{})==(200,False),"B initial policy")
expect(rpc("fixture_accept_policy",None,policy)[0] in (401,403,404),"anon acceptance denied")
# Change signature character, never print token or response body.
head,payload,sig=ta.split(".")
forged=head+"."+payload+"."+("A" if sig[0]!="A" else "B")+sig[1:]
expect(rpc("fixture_accept_policy",forged,policy)[0]==401,"invalid JWT denied")
expect(call(REST,"/saved_opportunities",{"opportunity_id":"before"},ta)[0]==403,"pre-policy save blocked")
expect(call(REST,"/account_interests",{"interests":["housing"]},ta)[0]==403,"pre-policy profile blocked")
expect(rpc("fixture_accept_policy",ta,{**policy,"t":"c"*64})==(200,False),"wrong digest rejected")
expect(rpc("fixture_accept_policy",ta,{**policy,"ack_notice":False})==(200,False),"missing notice rejected")
expect(rpc("fixture_accept_policy",ta,policy)==(200,True),"A acceptance")
expect(rpc("fixture_policy_current",ta,{})==(200,True),"A receipt")
expect(rpc("fixture_policy_current",tb,{})==(200,False),"B remains unaccepted")
expect(call(REST,"/saved_opportunities",{"opportunity_id":"a-only"},ta)[0]==201,"A own save")
expect(call(REST,"/account_interests",{"interests":["housing"],"age":21},ta)[0]==201,"A own profile")
expect(call(REST,"/saved_opportunities",None,tb)==(200,[]),"B cannot read A saves")
expect(call(REST,"/account_interests",None,tb)==(200,[]),"B cannot read A profile")
expect(rpc("fixture_accept_policy",tb,policy)==(200,True),"B acceptance")
expect(call(REST,"/saved_opportunities",{"user_id":a,"opportunity_id":"cross"},tb)[0]==403,"cross owner insert blocked")
expect(call(REST,"/account_interests?user_id=eq."+a,{"age":99},tb,"PATCH")==(200,[]),"cross owner update blocked")
expect(call(REST,"/saved_opportunities?user_id=eq."+a,None,tb,"DELETE")==(200,[]),"cross owner delete blocked")
status,data=call(REST,"/account_interests",None,ta)
expect(status==200 and len(data)==1 and data[0]["age"]==21,"A profile intact")
expect(call(REST,"/saved_opportunities",None,ta)[1][0]["opportunity_id"]=="a-only","A save intact")
expect(rpc("fixture_accept_policy",ta,policy)==(200,True),"idempotent receipt")
print("PASS: actual JWT verification, anonymous/forged token denial, policy mismatch, pre-policy write denial, per-account receipt and cross-account read/write/delete isolation")
