// Interest matching is not eligibility evaluation. No personal data leaves the device.
export const INTERESTS = {
 housing:{label:'주거',terms:['주거','월세','임차료','전세','임대주택','주택']},
 academic:{label:'학업·장학금',terms:['장학금','학자금','학비','등록금']},
 employment:{label:'취업·일자리',terms:['취업','채용','일자리','구직','인턴십']},
 startup:{label:'창업',terms:['창업','스타트업','사업화']},
 education:{label:'교육·훈련',terms:['직업훈련','교육과정','자격증','직무교육']},
 living:{label:'생활비·금융',terms:['생활비','교통비','생계비','대출','자산형성','융자']},
 health:{label:'건강',terms:['건강검진','의료비','심리상담','치료비']},
 participation:{label:'문화·활동',terms:['공모전','대외활동','봉사활동','문화예술','체육','여가']}
};
export function cleanInterests(value){
 return Array.isArray(value)?[...new Set(value.filter(v=>typeof v==='string'&&Object.hasOwn(INTERESTS,v)))]:[];
}
const normalize=v=>String(v??'').normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,'');
export function interestEvidence(row,selected){
 const title=normalize(row['서비스명']),summary=normalize(row['서비스목적요약']);
 let score=0,reasons=[];
 for(const key of cleanInterests(selected)){
  const item=INTERESTS[key];
  if(key==='startup'&&row.externalType==='startup'){
   score+=3;reasons.push(item.label+' · 제공처 분류');
  }else if(item.terms.some(v=>title.includes(normalize(v)))){
   score+=3;reasons.push(item.label+' · 공고명');
  }else if(item.terms.some(v=>summary.includes(normalize(v)))){
   score+=1;reasons.push(item.label+' · 안내 문구');
  }
 }
 return {score,reasons};
}
export function interestRecommendations(rows,selected,assess){
 if(!cleanInterests(selected).length)return [];
 const out=[];
 for(const row of rows){
  const a=assess(row);
  if(a.period==='closed'||a.matchRank===0||a.regionKind==='other')continue;
  const evidence=interestEvidence(row,selected);
  if(!evidence.score)continue;
  const available=['open','always','none','not_required'].includes(a.period);
  out.push({row,...evidence,period:a.period,regionUnknown:a.regionUnknown===true,
            priority:available?2:a.period==='upcoming'?1:0});
 }
 return out.sort((a,b)=>b.priority-a.priority||Number(a.regionUnknown)-Number(b.regionUnknown)||b.score-a.score||
  String(a.row['서비스명']).localeCompare(String(b.row['서비스명']),'ko')||
  String(a.row['서비스ID']).localeCompare(String(b.row['서비스ID'])));
}
