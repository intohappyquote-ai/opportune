// Interest matching is not eligibility evaluation. This module only ranks locally; it does not persist or transmit profiles.
export const INTERESTS = {
 housing:{label:'주거',terms:['주거','월세','임차료','월임대료','전세','임대주택','주택']},
 academic:{label:'학업·장학금',terms:['장학금','학자금','학비','등록금']},
 employment:{label:'취업·일자리',terms:['취업','채용','일자리','구직','인턴십','인턴']},
 startup:{label:'창업',terms:['창업','스타트업','사업화']},
 education:{label:'교육·훈련',terms:['직업훈련','교육과정','자격증','직무교육']},
 living:{label:'생활비·금융',terms:['생활비','교통비','생계비','대출','자산형성','융자']},
 health:{label:'건강',terms:['건강검진','의료비','심리상담','치료비']},
 participation:{label:'문화·활동',terms:['공모전','대외활동','봉사활동','문화예술','체육','여가']}
};
export function cleanInterests(value){
 return Array.isArray(value)?[...new Set(value.filter(v=>typeof v==='string'&&Object.hasOwn(INTERESTS,v)))]:[];
}
// Normalize within sentence/list boundaries, not across unrelated phrases.
const segments=v=>String(v??'').normalize('NFKC').toLowerCase()
 .split(/[.!?。！？;；,，\/|…\r\n]+/u)
 .map(s=>s.replace(/[^\p{L}\p{N}]+/gu,'')).filter(Boolean);
const orderedTerms=Object.fromEntries(Object.entries(INTERESTS).map(([key,item])=>
 [key,[...item.terms].sort((a,b)=>b.length-a.length)]));
function matchedTerm(parts,terms){
 return terms.find(term=>parts.some(part=>{
  // A narrow lexical guard: lending books/equipment is not itself evidence
  // of financial assistance. Independent financial terms remain searchable.
  const text=term==='대출'?part.replace(/(?:도서|책|장비|물품|공구|기기)대출/g,'#'):part;
  return text.includes(term);
 }));
}
function startupSource(row){
 // The existing external feed adapter supplies these three markers together.
 // A type string on an ordinary legacy row is not provider evidence.
 return row.externalSource==='kstartup'&&row.externalType==='startup'&&
  typeof row['서비스ID']==='string'&&/^kstartup:[A-Za-z0-9_-]{1,80}$/.test(row['서비스ID']);
}
function evidenceFor(row,selected){
 const title=segments(row['서비스명']),summary=segments(row['서비스목적요약']);
 let score=0,reasons=[];
 for(const key of selected){
  const item=INTERESTS[key];
  if(key==='startup'&&startupSource(row)){
   score+=3;reasons.push(item.label+' · K-Startup 제공처 분류');
   continue;
  }
  const titleTerm=matchedTerm(title,orderedTerms[key]);
  if(titleTerm){score+=3;reasons.push(item.label+' · 공고명 ('+titleTerm+')');continue;}
  const summaryTerm=matchedTerm(summary,orderedTerms[key]);
  if(summaryTerm){score+=1;reasons.push(item.label+' · 안내 문구 ('+summaryTerm+')');}
 }
 return {score,reasons};
}
export function interestEvidence(row,selected){
 return evidenceFor(row,cleanInterests(selected));
}
export function interestRecommendations(rows,selected,assess){
 const interests=cleanInterests(selected);
 if(!interests.length)return [];
 const out=[];
 for(const row of rows){
  const evidence=evidenceFor(row,interests);
  if(!evidence.score)continue;
  // Only the existing valid comparison ranks may enter this recommendation.
  // Unknown/malformed status is not an affirmative eligibility result.
  const a=assess(row);
  if(!a||![1,2].includes(a.matchRank)||a.period==='closed'||a.regionKind==='other')continue;
  const period=a.period==='not_required'?'none':
    ['open','always','none','upcoming','unknown'].includes(a.period)?a.period:'unknown';
  const available=['open','always','none'].includes(period);
  const regionUnknown=a.regionUnknown===true||
    (a.regionKind!=null&&!['match','related'].includes(a.regionKind));
  out.push({row,...evidence,period,regionUnknown,matchRank:a.matchRank,
            priority:available?2:period==='upcoming'?1:0});
 }
 return out.sort((a,b)=>b.priority-a.priority||Number(a.regionUnknown)-Number(b.regionUnknown)||b.matchRank-a.matchRank||b.score-a.score||
  String(a.row['서비스명']).localeCompare(String(b.row['서비스명']),'ko')||
  String(a.row['서비스ID']).localeCompare(String(b.row['서비스ID'])));
}

export function interestConditionLabel(rank){
 return rank===2?'입력 조건 일부 일치 · 세부 자격 확인 필요':'입력 조건 추가 확인 필요';
}
