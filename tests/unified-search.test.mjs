import { prepareIndex, preparePublicIndex, search, deadlineStatus, queryTerms, compileTerms, scoreFields, legacySearchFields, norm } from "../web/unified-search.mjs";

function runTests(prepareIndex,search,deadlineStatus){let passed=0;function check(name,condition){if(!condition)throw Error(name);passed++;}function row(id,title,summary,source,purposeCandidates=[],application={status:"unknown"}){return {id,title,summary,source:{key:source},purposeCandidates,application,provider:{name:"테스트 기관"},eligibility:{text:""},dates:{modified:"2026-12-01"}}}const rows=[row("gov24:1","경주 청년 월세 지원","주거비 지원","gov24",[{tag:"housing",status:"evidence_candidate"}],{status:"dated",start:"2026-12-01",end:"2026-12-31"}),row("youth:2","청년 임차료 지원","경주 거주 청년","youth",[{tag:"housing",status:"review"}]),row("kstartup:3","창업 교육","예비창업자 교육","kstartup",[{tag:"startup",status:"evidence_candidate"}],{status:"always"}),row("gov24:4","경주 청년 문화활동","공모전","gov24"),row("youth:5","청년 월세 지원","서울 거주","youth",[],{status:"dated",start:"2026-11-01",end:"2026-11-30"})];const doc={schemaVersion:1,taxonomyVersion:2,totalCount:rows.length,data:rows};const idx=prepareIndex(doc),today="2026-12-21";const q=(o)=>search(idx,{today,...o});check("multi-term and synonyms",q({query:"경주 청년 월세"}).total===2);check("exact title ranks first",q({query:"경주 청년 월세"}).items[0].row.id==="gov24:1");check("source filter",q({source:"kstartup"}).total===1);check("unclassified remains searchable",q({query:"공모전"}).total===1);check("candidate filter",q({purpose:"housing"}).total===2);check("evidence filter",q({purpose:"housing",evidenceOnly:true}).total===1);check("unknown not available",q({period:"available"}).total===2);check("closed preserved",q({period:"closed"}).total===1);check("pagination",q({limit:1,offset:1}).total===5&&q({limit:1,offset:1}).items.length===1);check("invalid date",deadlineStatus({status:"dated",start:"2026-02-30",end:"2026-12-31"},today)==="unknown");check("inclusive deadline",deadlineStatus({status:"dated",start:today,end:today},today)==="open");check("upcoming",deadlineStatus({status:"dated",start:"2026-12-22",end:"2026-12-31"},today)==="upcoming");check("one sided date not assumed open",deadlineStatus({status:"dated",end:"2026-12-31"},today)==="unknown");check("punctuation normalization",q({query:"경주 청년 월-세"}).total===2);let threw=false;try{prepareIndex({...doc,totalCount:6})}catch{threw=true}check("count mismatch",threw);threw=false;try{prepareIndex({...doc,totalCount:6,data:[...rows,rows[0]]})}catch{threw=true}check("duplicate ID",threw);return passed}
console.log("Synthetic search tests passed:", runTests(prepareIndex, search, deadlineStatus));

const row = {id:"gov24:test", title:"청년 월세 지원", source:{key:"gov24",reuseStatus:"verified"}, application:{status:"unknown"}};
const doc = {schemaVersion:1,taxonomyVersion:2,mode:"publication",totalCount:1,data:[row]};
const idx = preparePublicIndex(doc);
const today = "2026-12-21";
let additional = 0;
function check(name, condition) { if (!condition) throw Error(name); additional++; }
function rejects(value) { try { preparePublicIndex(value); return false; } catch { return true; } }
check("punctuation-only query is not browse-all", search(idx,{today,query:"!!!"}).total===0);
check("blank query remains browse-all", search(idx,{today,query:"  "}).total===1);
check("punctuation with valid query", search(idx,{today,query:"월세!"}).total===1);
check("verified publication index loads", idx.length===1);
check("internal preview is rejected", rejects({...doc,mode:"internal"}));
check("missing publication mode is rejected", rejects({...doc,mode:undefined}));
check("unverified source is rejected", rejects({...doc,data:[{...row,source:{...row.source,reuseStatus:"unverified"}}]}));
check("restricted source is rejected", rejects({...doc,data:[{...row,source:{...row.source,reuseStatus:"restricted"}}]}));
console.log("Additional search and publication guard tests passed:", additional);

const naturalRows = [
 {...row,id:"gov24:a",title:"경주시 청년 임차료 지원"},
 {...row,id:"gov24:b",title:"청년 장학금"},
 {...row,id:"gov24:c",title:"서울 청년 월세"}
];
const naturalIndex=preparePublicIndex({...doc,totalCount:3,data:naturalRows});
const find=q=>search(naturalIndex,{today,query:q});
check("compound query",find("경주월세").total===1);
check("natural request",find("청년 장학금 신청하고 싶어").total===1);
check("no broadening for unknown content",find("부산 월세 찾아줘").total===0);
check("filler-only query does not browse all",find("찾아줘").total===0);
console.log("Total additional checks:",additional);

const legacy = legacySearchFields({"서비스명":"청년 임차료 지원","소관기관명":"경주시","서비스분야":"주거·자립"});
check("legacy compound search",scoreFields(legacy,compileTerms("경주월세")).score>0);
check("legacy conversational search",scoreFields(legacy,compileTerms("청년 월세 찾아줘")).score>0);
check("legacy wrong region not matched by text",scoreFields(legacy,compileTerms("서울 월세")).score===-1);
check("legacy aliases retained",scoreFields(legacy,compileTerms("주택")).score>0);
check("region token split before inference",queryTerms("경주월세").join(" ")==="경주 월세");
console.log("All additional checks:",additional);

// Hand-labeled Korean search cases over synthetic rows only. Compare result
// identities, not just counts, and exercise the shared legacy search path.
const benchRows=[
  {id:"gov24:h",title:"경주 청년 임차료 지원",summary:"주거비 지원"},
  {id:"gov24:s",title:"서울 청년 월세 지원",summary:"주거비 지원"},
  {id:"gov24:a",title:"대학생 장학금 지원",summary:"학비 지원"},
  {id:"gov24:j",title:"청년 채용 공고",summary:"취업 상담"},
  {id:"gov24:c",title:"청년 사업화 지원",summary:"예비 창업 교육"},
  {id:"gov24:m",title:"심리상담 지원",summary:"상담 프로그램"},
  {id:"gov24:t",title:"가상 공고",categories:["생활","비용"],searchTerms:["청소년","교육비"]},
].map(r=>({...r,source:{key:"gov24",reuseStatus:"verified"},application:{status:"unknown"}}));
const benchIndex=preparePublicIndex({...doc,totalCount:benchRows.length,data:benchRows});
const legacyBench=benchRows.map(r=>({id:r.id,fields:legacySearchFields({
  "서비스명":r.title,"서비스목적요약":r.summary
})}));
const benchCases=[
  ["경주 월세를 찾아줘",["h"]],
  ["경주월세를",["h"]],
  ["대학생장학금지원",["a"]],
  ["대학생 장학금은 신청하고 싶어요",["a"]],
  ["청년일자리를 추천해줘",["j"]],
  ["청년창업지원",["c"]],
  ["마음건강을 알려줘",["m"]],
  ["경주 월세 지원을",["h"]],
  ["청년월세",["h","s"]],
  ["청년 월세 신청하고싶어",["h","s"]],
  ["부산 월세를",[]],
  ["월세 말고 장학금",[]],
  ["장학금제도",[]],
  ["생활비",[],false],
  ["소년교",[],false],
  ["청년 월세 지원을 알려주세요",["h","s"]],
  ["추천해줘",[]],
  ["청년 대책",[]],
  ["장학금 지원금",[]],
  ["대학생 장학금",["a"]],
  ["청년 취업",["j"]],
  ["장학금 신청하고싶어요",["a"]],
  ["청년 창업",["c"]],
  ["마음건강",["m"]],
];
const benchFailures=[];
let benchPassed=0,benchTotal=0;
function benchCheck(label,actual,expected){
  benchTotal++;
  if(JSON.stringify(actual)===JSON.stringify(expected))benchPassed++;
  else benchFailures.push({label,expected,actual});
}
for(const [q,ids,legacyApplicable=true] of benchCases){
  const expected=ids.map(id=>"gov24:"+id).sort();
  benchCheck("index: "+q,search(benchIndex,{today,query:q}).items.map(x=>x.row.id).sort(),expected);
  if(legacyApplicable){
    benchCheck("legacy: "+q,legacyBench.filter(x=>scoreFields(x.fields,compileTerms(q)).score>=0).map(x=>x.id).sort(),expected);
  }
}
benchCheck("retain unknown particle-like token",queryTerms("지원자가"),["지원자가"]);
benchCheck("retain negation-like content",queryTerms("장학금 말고 월세"),["장학금","말고","월세"]);
benchCheck("known compound plus particle",queryTerms("대학생장학금을"),["대학생","장학금"]);
benchCheck("direct evidence wins an equal-score tie",
  scoreFields(legacySearchFields({"서비스명":"창업 교육","서비스목적요약":"사업화"}),
    compileTerms("사업화")).matchedTerms,[{term:"사업화",matchType:"direct"}]);
console.log("Korean exact-result benchmark:",benchPassed+"/"+benchTotal);
if(benchFailures.length){
  console.error(JSON.stringify(benchFailures,null,2));
  throw Error("Korean benchmark failures: "+benchFailures.length);
}


 // Explicit comma-separated query terms, including full-width punctuation.
 const commaCases=[
   ["경주,월세,청년",["경주","월세","청년"],["gov24:h"]],
   ["경주、월세、청년",["경주","월세","청년"],["gov24:h"]],
   ["경주，월세，청년",["경주","월세","청년"],["gov24:h"]],
   ["경주, 지원, 월세",["경주","지원","월세"],["gov24:h"]],
   ["서울,월세,청년",["서울","월세","청년"],["gov24:s"]],
   ["부산,월세,청년",["부산","월세","청년"],[]],
   ["월세,말고,장학금",["월세","말고","장학금"],[]],
   [",,,",[],[]],
 ];
 let commaPassed=0;
 for(const [q,terms,ids] of commaCases){
   check("comma terms: "+q,JSON.stringify(queryTerms(q))===JSON.stringify(terms)); commaPassed++;
   check("comma index: "+q,JSON.stringify(search(benchIndex,{today,query:q}).items.map(x=>x.row.id).sort())===JSON.stringify(ids)); commaPassed++;
   if(terms.length){check("comma legacy: "+q,JSON.stringify(legacyBench.filter(x=>scoreFields(x.fields,compileTerms(q)).score>=0).map(x=>x.id).sort())===JSON.stringify(ids)); commaPassed++;}
 }
 check("preserve numeric thousands separator",JSON.stringify(queryTerms("1,000"))===JSON.stringify(["1000"]));commaPassed++;
 check("preserve full-width numeric separator",JSON.stringify(queryTerms("１，０００"))===JSON.stringify(["1000"]));commaPassed++;
 check("mixed comma and number",JSON.stringify(queryTerms("청년,1,000,월세"))===JSON.stringify(["청년","1000","월세"]));commaPassed++;
 check("legacy comma query across distinct fields",scoreFields(legacySearchFields({"서비스명":"청년 임차료 지원","소관기관명":"경주시"}),compileTerms("경주,월세,청년")).score>0);commaPassed++;
 console.log("Comma boundary regression checks passed:",commaPassed);

{
 const {compileTerms,scoreFields}=await import('../web/unified-search.mjs');
 const fields=[['청년월세지원',12]];
 if(scoreFields(fields,compileTerms('월세 임차료')).score!==scoreFields(fields,compileTerms('월세')).score)throw Error('Synonym repetition inflated relevance');
 if(compileTerms('월세 임차료 청년').length!==2)throw Error('Independent constraint lost');
}

for(const title of ['청년월세지원','청년임차료지원']){
 const fields=[[title,12]];
 check('synonym order invariant '+title,scoreFields(fields,compileTerms('월세 임차료')).score===scoreFields(fields,compileTerms('임차료 월세')).score);
 check('both explicit aliases direct '+title,scoreFields(fields,compileTerms('월세 임차료')).score===24);
}
