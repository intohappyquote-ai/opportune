import assert from 'node:assert/strict';
import {adaptExternalIndex} from '../web/external-feed.mjs';
import {cleanInterests,interestEvidence,interestRecommendations} from '../web/interest-recommendations.mjs';
const row=(id,title,summary='',extra={})=>({'서비스ID':id,'서비스명':title,'서비스목적요약':summary,...extra});
const a=row('a','대학생 장학금'), b=row('b','청년 지원','장학금 지급'), c=row('c','창업 지원','',{externalType:'startup'}), d=row('d','장학금 마감');
const assess=r=>({period:r===d?'closed':r===a?'open':'unknown',matchRank:1,regionKind:'unknown',regionUnknown:r===b});
assert.deepEqual(cleanInterests(['academic','bad','academic',null]),['academic']);
assert.equal(interestEvidence(a,['academic']).score,3);
assert.equal(interestEvidence(b,['academic']).score,1);
assert.equal(interestEvidence(c,['startup']).score,3);
assert.equal(interestEvidence(c,['academic']).score,0);
assert.deepEqual(interestRecommendations([b,a,c,d],['academic'],assess).map(x=>x.row['서비스ID']),['a','b']);
assert.equal(interestRecommendations([a],['academic'],()=>({period:'open',matchRank:0})).length,0);
assert.equal(interestRecommendations([a],['academic'],()=>({period:'open',regionKind:'other'})).length,0);
assert.equal(interestRecommendations([b],['academic'],assess)[0].regionUnknown,true);
assert.equal(interestRecommendations([a],[],assess).length,0);
console.log('Interest recommendation checks: 10/10');

// Hand-labeled, synthetic relevance and safety cases; no actual user profile.
const open=()=>({period:'open',matchRank:1});
const checks=[];
function trial(label,fn){try{fn();checks.push({label,ok:true})}catch(e){checks.push({label,ok:false,error:e.message})}}
const expectScore=(title,summary,selected,expected,extra={})=>
  assert.equal(interestEvidence(row('fixture',title,summary,extra),selected).score,expected);
trial('housing: spaced monthly rent',()=>expectScore('청년 월 임대료 지원','',['housing'],3));
trial('employment: intern recruitment',()=>expectScore('청년 인턴 모집','',['employment'],3));
trial('living: library lending is not a financial loan',()=>expectScore('도서 대출 서비스','',['living'],0));
trial('living: equipment lending is not a financial loan',()=>expectScore('장비대출 지원','',['living'],0));
trial('living: book lending and actual living expenses',()=>expectScore('도서 대출 및 생활비 지원','',['living'],3));
trial('living: genuine separate financial loan remains',()=>expectScore('도서 대출과 청년 대출 지원','',['living'],3));
trial('living: summary-only lending is not financial',()=>expectScore('지역 프로그램','책 대출 서비스 제공',['living'],0));
trial('living: financial loan remains',()=>expectScore('청년 대출 지원','',['living'],3));
trial('academic: punctuation must not invent a word',()=>expectScore('장학 안내','장학. 금요일 접수',['academic'],0));
trial('academic: spacing within word remains searchable',()=>expectScore('장학 금 지원','',['academic'],3));
trial('academic: unrelated summary not matched',()=>expectScore('도서관 시설','문화 공간 제공',['academic'],0));
trial('actual source metadata permits startup evidence',()=>expectScore('기업 성장 지원','',['startup'],3,
  {'서비스ID':'kstartup:fixture',externalSource:'kstartup',externalType:'startup'}));
trial('unsupported external type alone does not establish provider classification',()=>expectScore('지역 박람회','',['startup'],0,{externalType:'startup'}));
trial('mismatched source identity does not establish provider classification',()=>expectScore('지역 박람회','',['startup'],0,
  {externalSource:'kstartup',externalType:'startup'}));
trial('unrelated source classification is not startup evidence',()=>expectScore('지역 박람회','',['startup'],0,
  {'서비스ID':'other:fixture',externalSource:'other',externalType:'startup'}));
trial('title reason includes the actual matched term',()=>assert.deepEqual(
  interestEvidence(row('x','청년 임대주택 지원'),['housing']).reasons,['주거 · 공고명 (임대주택)']));
trial('summary reason identifies the actual term',()=>assert.deepEqual(
  interestEvidence(row('x','청년 지원','장학금 지급'),['academic']).reasons,['학업·장학금 · 안내 문구 (장학금)']));
trial('source classification reason identifies source',()=>assert.deepEqual(
  interestEvidence(row('kstartup:fixture','기업 성장 지원','',{externalSource:'kstartup',externalType:'startup'}),['startup']).reasons,
  ['창업 · K-Startup 제공처 분류']));
trial('multiple selected interests counted once each',()=>assert.deepEqual(
  interestEvidence(row('x','장학금 및 주거 지원','등록금 학비'),['academic','housing','academic']).score,6));
trial('no selection means no assessment',()=>assert.deepEqual(
  interestRecommendations([a],[],()=>{throw Error('unexpected assessment') }),[]));
trial('unrelated rows do not trigger profile comparison',()=>{
  let called=0;
  const result=interestRecommendations([a,c],['academic'],()=>{called++;return open()});
  assert.equal(called,1);assert.equal(result.length,1);
});
trial('missing assessment cannot produce a recommendation',()=>assert.deepEqual(
  interestRecommendations([a],['academic'],()=>null),[]));
trial('invalid rank cannot produce a recommendation',()=>assert.deepEqual(
  interestRecommendations([a],['academic'],()=>({period:'open',matchRank:'0'})),[]));
trial('missing rank cannot produce a recommendation',()=>assert.deepEqual(
  interestRecommendations([a],['academic'],()=>({period:'open'})),[]));
trial('invalid period stays explicitly unknown',()=>assert.equal(
  interestRecommendations([a],['academic'],()=>({period:'invalid',matchRank:1}))[0].period,'unknown'));
trial('not-required alias uses existing display period',()=>assert.equal(
  interestRecommendations([a],['academic'],()=>({period:'not_required',matchRank:1}))[0].period,'none'));
trial('unknown region must not lose warning',()=>assert.equal(
  interestRecommendations([a],['academic'],()=>({period:'open',matchRank:1,regionKind:'unknown',regionUnknown:false}))[0].regionUnknown,true));
trial('region not selected does not invent a mismatch warning',()=>assert.equal(
  interestRecommendations([a],['academic'],open)[0].regionUnknown,false));
trial('closed, rank-zero, other-region exclusions retained',()=>{
  const rows=[row('closed','장학금'),row('rank','장학금'),row('other','장학금'),row('ok','장학금')];
  const results=interestRecommendations(rows,['academic'],x=>({
    period:x['서비스ID']==='closed'?'closed':'open',
    matchRank:x['서비스ID']==='rank'?0:1,
    regionKind:x['서비스ID']==='other'?'other':'match'
  }));
  assert.deepEqual(results.map(x=>x.row['서비스ID']),['ok']);
});
trial('period priority preserved: available, upcoming, unknown',()=>{
  const rows=[row('unknown','장학금'),row('upcoming','장학금'),row('open','장학금')];
  assert.deepEqual(interestRecommendations(rows,['academic'],r=>({period:r['서비스ID'],matchRank:1}))
    .map(x=>x.row['서비스ID']),['open','upcoming','unknown']);
});
trial('region and title evidence ranking preserved',()=>{
  const rows=[row('unknown','장학금'),row('summary','일반 안내','장학금'),row('title','장학금')];
  assert.deepEqual(interestRecommendations(rows,['academic'],r=>({period:'open',matchRank:1,
    regionKind:r['서비스ID']==='unknown'?'unknown':'match',regionUnknown:r['서비스ID']==='unknown'}))
    .map(x=>x.row['서비스ID']),['title','summary','unknown']);
});
trial('synthetic external adapter contract supplies source evidence',()=>{
  const feedRow={id:'kstartup:fixture',title:'기업 성장 지원',type:'startup',summary:null,
    provider:{name:'가상 기관'},source:{key:'kstartup',recordId:'fixture',
      url:'https://www.k-startup.go.kr/example',licenseUrl:'https://www.data.go.kr/data/15125364/openapi.do',
      reuseStatus:'verified',collectedAt:'2026-12-21T00:00:00Z'},
    categories:[],eligibility:{text:null,classification:null},application:{status:'unknown'}};
  const [adapted]=adaptExternalIndex({schemaVersion:1,taxonomyVersion:2,mode:'publication',totalCount:1,data:[feedRow]});
  const result=interestRecommendations([adapted],['startup'],()=>({period:'unknown',matchRank:1,regionKind:'unknown'}));
  assert.equal(result.length,1);
  assert.deepEqual(result[0].reasons,['창업 · K-Startup 제공처 분류']);
  assert.equal(result[0].regionUnknown,true);
  assert.equal(result[0].period,'unknown');
});
const failed=checks.filter(x=>!x.ok);
console.log('Synthetic recommendation quality:',(checks.length-failed.length)+'/'+checks.length);
if(failed.length){console.error(JSON.stringify(failed,null,2));throw Error('Recommendation quality failures: '+failed.length)}

{
 const {interestRecommendations}=await import('../web/interest-recommendations.mjs');
 const rows=[{'서비스ID':'a','서비스명':'월세 지원'},{'서비스ID':'b','서비스명':'주거 지원'}];
 const result=interestRecommendations(rows,['housing'],r=>({matchRank:r['서비스ID']==='b'?2:1,period:'open',regionKind:'match'}));
 if(result[0]?.row['서비스ID']!=='b')throw Error('Known profile comparison must precede uncertain comparison at equal availability and region');
}

{
 const {interestConditionLabel}=await import('../web/interest-recommendations.mjs');
 assert.equal(interestConditionLabel(2),'입력 조건 일부 일치 · 세부 자격 확인 필요');
 for(const rank of [1,0,null,undefined,3])assert.equal(interestConditionLabel(rank),'입력 조건 추가 확인 필요');
}
