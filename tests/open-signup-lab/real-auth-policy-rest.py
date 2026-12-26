"""Real Auth JWT -> PostgREST -> existing RLS plus held policy. Synthetic identities only."""
import base64
import hashlib
import hmac
import json
import os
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
def deletion():
    # A real local admin JWT, not a production service-role credential.
    # The random secret is passed only to this disposable process, never printed.
    def b64(value):
        return base64.urlsafe_b64encode(value).decode().rstrip("=")
    header=b64(json.dumps({"alg":"HS256","typ":"JWT"}).encode())
    payload=b64(json.dumps({"role":"service_role","aud":"authenticated","exp":int(time.time())+120}).encode())
    unsigned=header+"."+payload
    admin=unsigned+"."+b64(hmac.new(os.environ["FIXTURE_JWT_SECRET"].encode(),unsigned.encode(),hashlib.sha256).digest())
    a,ta=login("fixture-a")
    b,tb=login("fixture-b")
    status,session=call(AUTH,"/token?grant_type=password",{"email":"fixture-a@example.com","password":"Fixture-only-Strong-password-123!"})
    expect(status==200 and bool(session.get("refresh_token")),"A refresh token obtained")
    ta=session["access_token"]
    refresh=session["refresh_token"]
    def rpc(name,token,body):
        return call(REST,"/rpc/"+name,body,token)
    new={"v":"fixture-v2","t":"c"*64,"n":"b"*64,"accept_terms":True,"ack_notice":True}
    expect(rpc("fixture_accept_policy",tb,new)==(200,True),"B reaccepts before A deletion")
    expect(call(REST,"/saved_opportunities",{"opportunity_id":"b-only"},tb)[0]==201,"B saved data")
    expect(call(REST,"/account_interests",{"interests":["housing"],"age":30},tb)[0]==201,"B profile")
    expect(call(AUTH,"/admin/users/"+a,None,tb,"DELETE")[0] in (401,403),"ordinary B token cannot delete A")
    expect(call(AUTH,"/user",None,ta)[0]==200,"A still exists before admin deletion")
    status,_=call(AUTH,"/admin/users/"+a,{"should_soft_delete":False},admin,"DELETE")
    expect(status==200,"actual Auth hard delete HTTP "+str(status))
    expect(call(AUTH,"/user",None,ta)[0] in (401,403,404),"deleted identity cannot be verified")
    status,data=call(AUTH,"/token?grant_type=refresh_token",{"refresh_token":refresh})
    expect(status in (400,401,403,404) and not (isinstance(data,dict) and data.get("access_token")),"deleted identity cannot refresh")
    # A previously issued JWT may remain cryptographically valid until expiration.
    # Prove no residual app data access or receipt recreation, not instant JWT revocation.
    for table in ("saved_opportunities","account_interests"):
        status,data=call(REST,"/"+table,None,ta)
        expect((status==200 and data==[]) or status in (401,403),"deleted identity reads no rows")
    status,data=rpc("fixture_policy_current",ta,{})
    expect((status==200 and data is False) or status in (401,403),"deleted identity has no current receipt")
    status,data=rpc("fixture_accept_policy",ta,new)
    expect(status in (401,403) or (status==409 and data.get("code")=="23503"),"deleted identity cannot recreate receipt")
    expect(call(REST,"/saved_opportunities",{"opportunity_id":"deleted-write"},ta)[0] in (401,403,409),"deleted identity cannot save")
    expect(call(REST,"/account_interests",{"interests":["housing"]},ta)[0] in (401,403,409),"deleted identity cannot create profile")
    status,data=call(REST,"/saved_opportunities",None,tb)
    expect(status==200 and len(data)==1 and data[0]["opportunity_id"]=="b-only","B save preserved")
    status,data=call(REST,"/account_interests",None,tb)
    expect(status==200 and len(data)==1 and data[0]["age"]==30,"B profile preserved")
    expect(rpc("fixture_policy_current",tb,{})==(200,True),"B receipt preserved")
    c,tc=member("fixture-a")
    expect(c!=a and c!=b,"re-registration receives new identity")
    expect(rpc("fixture_policy_current",tc,{})==(200,False),"re-registration needs fresh acknowledgement")
    expect(call(REST,"/saved_opportunities",None,tc)==(200,[]),"no old saves restored")
    expect(call(REST,"/account_interests",None,tc)==(200,[]),"no old profile restored")
    expect(call(REST,"/saved_opportunities",{"opportunity_id":"preaccept-c"},tc)[0]==403,"re-registration blocked before receipt")
    expect(rpc("fixture_accept_policy",tc,new)==(200,True),"new identity receipt")
    expect(call(REST,"/saved_opportunities",{"opportunity_id":"c-only"},tc)[0]==201,"new account own save")
    expect(call(REST,"/account_interests",{"interests":["education"],"age":25},tc)[0]==201,"new account own profile")
    status,data=call(REST,"/saved_opportunities",None,ta)
    expect((status==200 and data==[]) or status in (401,403),"old token cannot access re-registered identity")
    print("PASS: actual admin hard deletion, refresh denial, stale JWT data isolation, surviving member and clean re-registration")
if len(sys.argv)>1:
    expect(sys.argv[1:] in (["rotation"],["deletion"]),"unknown phase")
    (rotation if sys.argv[1]=="rotation" else deletion)()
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
