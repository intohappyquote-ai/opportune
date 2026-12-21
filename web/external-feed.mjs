// Optional approved metadata feed. Never load internal experiment files.
import {preparePublicIndex, deadlineStatus} from './unified-search.mjs';
const CATALOG='https://www.data.go.kr/data/15125364/openapi.do';
function officialLink(value) {
  try {
    const u=new URL(value);
    return u.protocol==='https:' && !u.username && !u.password && !u.port &&
      (u.hostname==='k-startup.go.kr'||u.hostname.endsWith('.k-startup.go.kr'));
  } catch { return false; }
}
export function adaptExternalIndex(doc) {
  return preparePublicIndex(doc).map(({row:r})=>{
    const s=r.source, a=r.application;
    if(s.key!=='kstartup'||s.licenseUrl!==CATALOG||
       !/^[A-Za-z0-9_-]{1,80}$/.test(s.recordId)||r.id!=='kstartup:'+s.recordId||
       r.type!=='startup'||!officialLink(s.url)||
       r.summary!==null||r.eligibility?.text!==null||r.eligibility?.classification!==null||
       !a||!['dated','unknown'].includes(a.status))
      throw Error('Unexpected external publication record');
    const valid=a.status==='dated'&&!!a.start&&!!a.end&&deadlineStatus(a,'2000-01-01')!=='unknown'&&/^\d{4}-\d{2}-\d{2}$/.test(a.start)&&/^\d{4}-\d{2}-\d{2}$/.test(a.end);
    return {
      '서비스ID':r.id,'서비스명':r.title,'서비스목적요약':'신청 자격과 지원 내용은 공식 공고에서 확인하세요.',
      '서비스분야':'창업','소관기관명':r.provider?.name||'기관 확인 필요','소관기관유형':'미확인',
      '상세조회URL':s.url,'신청기한':valid?a.start+' ~ '+a.end:'','지원대상':'',
      '사용자구분':'','수정일시':'','등록일시':'',
      externalSource:'kstartup',externalType:'startup',externalCollectedAt:s.collectedAt
    };
  });
}
export async function loadExternalIndex(fetcher=fetch) {
  try {
    const res=await fetcher('./publication/kstartup.json',{signal:AbortSignal.timeout(5000)});
    if(!res.ok)return {rows:[],status:res.status===404?'unavailable':'error'};
    return {rows:adaptExternalIndex(await res.json()),status:'ready'};
  } catch {return {rows:[],status:'error'};}
}
