// Search relevance only; no eligibility determination.
const groups = [["월세","임차료","월임대료"],["장학금","학비","등록금","학자금"],["일자리","채용","취업","구직"],["인턴","인턴십"],["창업","스타트업","사업화"],["직업훈련","직무교육"],["심리상담","마음건강"],["교통비","교통비지원"],["생활비","생계비"],["대학생","대학재학생"],["주거","주택"]];

function norm(v){return String(v??"").normalize("NFKC").toLowerCase().replace(/[^\p{L}\p{N}]+/gu,"")}

function dateKey(v){if(typeof v!=="string"||!/^\d{4}-\d{2}-\d{2}$/.test(v))return null;const d=new Date(v+"T00:00:00Z");return Number.isFinite(d.getTime())&&d.toISOString().slice(0,10)===v?v:null}

function deadlineStatus(application,today){if(!dateKey(today))throw new Error("today must be a valid YYYY-MM-DD date");const a=application??{};if(a.status==="always"||a.status==="not_required")return a.status;if(a.status!=="dated")return "unknown";const start=dateKey(a.start),end=dateKey(a.end);if((a.start&&!start)||(a.end&&!end)||(start&&end&&start>end))return "unknown";if(end&&today>end)return "closed";if(start&&today<start)return "upcoming";return start&&end?"open":"unknown"}

function prepareIndex(doc){if(doc.schemaVersion!==1||doc.taxonomyVersion!==2||!Array.isArray(doc.data)||doc.totalCount!==doc.data.length)throw new Error("Invalid search index");const seen=new Set();return doc.data.map(row=>{if(typeof row.id!=="string"||!row.id||seen.has(row.id)||typeof row.title!=="string"||!row.title.trim())throw new Error("Invalid or duplicate record");seen.add(row.id);const fields=[[row.title,12],[row.summary,6],[row.provider?.name,5],...(row.categories??[]).map(v=>[v,4]),[row.eligibility?.text,3],...(row.searchTerms??[]).map(v=>[v,2])].map(([v,w])=>[norm(v),w]);return {row,fields}})}

// Limited, dictionary-based Korean query cleanup, not general language
// understanding. Unknown words (including possible constraints/negation) stay.
const aliasVocabulary = groups.flat().sort((a,b)=>b.length-a.length);
const compoundVocabulary = [...new Set([...aliasVocabulary,
  "청년","지원금","지원","공고","사업","모집","신청","교육","대상"
])].sort((a,b)=>b.length-a.length);
const knownTerms = new Set(compoundVocabulary);
const fillers = new Set(["신청하고","싶어","싶어요","찾아줘","찾아주세요","알려줘","알려주세요","있나요","있을까",
  "신청하고싶어","신청하고싶어요","추천해줘","추천해주세요","찾고싶어","찾고싶어요"]);
const caseParticles = ["을","를","은","는","이","가","도"];

function splitKnown(word) {
  if (knownTerms.has(word)) return [word];
  // Use only complete dictionary segmentation; no partial word removal.
  if (word.length > 80) return null;
  const parts=[];
  let rest=word;
  while (rest) {
    const part=compoundVocabulary.find(v=>rest.startsWith(v));
    if (!part) return null;
    parts.push(part);
    rest=rest.slice(part.length);
  }
  return parts.length>1?parts:null;
}

function splitAliasSuffix(word) {
  // Preserve existing region/compound behavior: never drop the unknown prefix.
  const suffix=aliasVocabulary.find(v=>word.endsWith(v)&&word.length-v.length>=2);
  return suffix?[word.slice(0,-suffix.length),suffix]:null;
}

function splitQueryWord(word) {
  if (knownTerms.has(word)) return [word];
  for (const particle of caseParticles) {
    if (!word.endsWith(particle) || word.length<=particle.length) continue;
    const stem=word.slice(0,-particle.length);
    // Strip a grammatical particle only if the stem has dictionary evidence.
    const parts=splitKnown(stem)??splitAliasSuffix(stem);
    if (parts) return parts;
  }
  return splitKnown(word)??splitAliasSuffix(word)??[word];
}

function queryTerms(query) {
  // Commas separate search terms, except between ASCII digits (e.g. 1,000).
  // NFKC also handles full-width commas and digits. Keep hyphens/slashes
  // under the existing normalization rules; do not infer OR or negation.
  const separated = String(query).normalize("NFKC").replace(/,(?![0-9])|(?<![0-9]),|、/gu," ");
  const words = separated.trim().split(/\s+/).map(norm).filter(Boolean);
  const cleaned = words.filter(w => !fillers.has(w));
  // A request consisting only of fillers must not become a browse-all query.
  return [...new Set((cleaned.length ? cleaned : words).flatMap(splitQueryWord))];
}

// Shared with the existing GOV24 page; keep the region and profile filters there.
function compileTerms(query) {
  const terms=new Map();
  for(const w of queryTerms(query)){
    const group=groups.find(g=>g.includes(w))??[w],key=group[0];
    if(!terms.has(key))terms.set(key,{w,alt:group.filter(a=>a!==w),direct:[w]});
    else terms.get(key).direct.push(w);
  }
  return [...terms.values()];
}
function scoreFields(fields, terms) {
  let score=0;
  const matchedTerms=[];
  for (const {w,alt,direct=[w]} of terms) {
    let best=0,matchType="";
    for (const [field,weight] of fields) {
      if (direct.some(a=>field.includes(a))&&(weight*2>best||(weight*2===best&&matchType==="related"))) {best=weight*2;matchType="direct";}
      else if (alt.some(a=>field.includes(a))&&weight>best) {best=weight;matchType="related";}
    }
    if (!best) return {score:-1,matchedTerms};
    score+=best;matchedTerms.push({term:w,matchType});
  }
  return {score,matchedTerms};
}
function legacySearchFields(row) {
  return [row["서비스명"],row["서비스목적요약"],row["소관기관명"],row["서비스분야"],row["지원대상"],""]
    .map((v,i)=>[norm(v),[12,6,5,4,3,2][i]]);
}

function search(index,options){const {query="",source="",purpose="",evidenceOnly=false,period="all",today,limit=30,offset=0}=options??{};if(!dateKey(today))throw new Error("today must be a valid YYYY-MM-DD date");if(!Number.isInteger(limit)||limit<1||limit>200||!Number.isInteger(offset)||offset<0)throw new Error("Invalid pagination");if(!["all","open","always","not_required","upcoming","closed","unknown","available"].includes(period))throw new Error("Invalid period");const terms=compileTerms(query);const full=norm(query);if(String(query).trim()&&!full)return {total:0,offset,items:[]};const results=[];for(const {row,fields} of index){if(source&&row.source?.key!==source)continue;const candidates=Array.isArray(row.purposeCandidates)?row.purposeCandidates:[];const purposeEvidence=purpose?candidates.find(c=>c.tag===purpose):null;if(purpose&&(!purposeEvidence||(evidenceOnly&&!["priority_candidate","evidence_candidate"].includes(purposeEvidence.status))))continue;const status=deadlineStatus(row.application,today);if(period!=="all"&&(period==="available"?!["open","always","not_required"].includes(status):period!==status))continue;let {score,matchedTerms}=scoreFields(fields,terms);if(score<0)continue;if(full&&fields[0][0].includes(full))score+=8;results.push({row,score,matchedTerms,deadlineStatus:status,purposeEvidence:purposeEvidence??null})}results.sort((a,b)=>b.score-a.score||String(b.row.dates?.modified??b.row.dates?.registered??"").localeCompare(String(a.row.dates?.modified??a.row.dates?.registered??""))||a.row.id.localeCompare(b.row.id));return {total:results.length,offset,items:results.slice(offset,offset+limit)}}

// Public pages must use this entry point, not the internal preview loader.
function preparePublicIndex(doc) {
  if (doc?.mode !== "publication" || !Array.isArray(doc.data) ||
      doc.data.some(row => row?.source?.reuseStatus !== "verified")) {
    throw new Error("Public search requires a publication index with verified reuse rights");
  }
  return prepareIndex(doc);
}

export { prepareIndex, preparePublicIndex, search, deadlineStatus, queryTerms, compileTerms, scoreFields, legacySearchFields, norm };
