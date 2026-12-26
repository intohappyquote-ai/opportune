// Offline review helper. Accepts scope text only, never URLs or tokens.
const aliases=new Map([['openid','openid'],['email','email'],['profile','profile'],['https://www.googleapis.com/auth/userinfo.email','email'],['https://www.googleapis.com/auth/userinfo.profile','profile']]);
export function auditGoogleScopes(value){
 if(typeof value!=='string'||value.length>512||!value.trim())return {status:'unverified'};
 const scopes=value.trim().split(/\s+/);
 if(scopes.some(s=>!aliases.has(s)))return {status:'unexpected-scope'};
 const normalized=[...new Set(scopes.map(s=>aliases.get(s)))].sort();
 return {status:normalized.length===3?'expected':'incomplete',scopes:normalized};
}
