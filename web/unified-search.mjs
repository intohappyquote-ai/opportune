// Search relevance only; no eligibility determination.
const groups = [["월세","임차료","월임대료"],["장학금","학비","등록금","학자금"],["일자리","채용","취업"],["인턴","인턴십"],["창업","스타트업"],["직업훈련","직무교육"],["심리상담","마음건강"],["교통비","교통비지원"]];

function norm(v){return String(v??"").normalize("NFKC").toLowerCase().replace(/[^\p{L}\p{N}]+/gu,"")}

function dateKey(v){if(typeof v!=="string"||!/^\d{4}-\d{2}-\d{2}$/.test(v))return null;const d=new Date(v+"T00:00:00Z");return Number.isFinite(d.getTime())&&d.toISOString().slice(0,10)===v?v:null}

function deadlineStatus(application,today){if(!dateKey(today))throw new Error("today must be a valid YYYY-MM-DD date");const a=application??{};if(a.status==="always"||a.status==="not_required")return a.status;if(a.status!=="dated")return "unknown";const start=dateKey(a.start),end=dateKey(a.end);if((a.start&&!start)||(a.end&&!end)||(start&&end&&start>end))return "unknown";if(end&&today>end)return "closed";if(start&&today<start)return "upcoming";return start&&end?"open":"unknown"}

function prepareIndex(doc){if(doc.schemaVersion!==1||doc.taxonomyVersion!==2||!Array.isArray(doc.data)||doc.totalCount!==doc.data.length)throw new Error("Invalid search index");const seen=new Set();return doc.data.map(row=>{if(typeof row.id!=="string"||!row.id||seen.has(row.id)||typeof row.title!=="string"||!row.title.trim())throw new Error("Invalid or duplicate record");seen.add(row.id);const fields=[[row.title,12],[row.summary,6],[row.provider?.name,5],[(row.categories??[]).join(" "),4],[row.eligibility?.text,3],[(row.searchTerms??[]).join(" "),2]].map(([v,w])=>[norm(v),w]);return {row,fields}})}

// Limited Korean query cleanup, not general natural-language understanding.
function queryTerms(query) {
  const words = String(query).trim().split(/\s+/).map(norm).filter(Boolean);
  const fillers = new Set(["신청하고","싶어","싶어요","찾아줘","찾아주세요","알려줘","알려주세요","있나요","있을까"]);
  const cleaned = words.filter(w => !fillers.has(w));
  const vocabulary = groups.flat().sort((a,b)=>b.length-a.length);
  return [...new Set((cleaned.length ? cleaned : words).flatMap(w => {
    if (vocabulary.includes(w)) return [w];
    const suffix = vocabulary.find(v => w.endsWith(v) && w.length-v.length>=2);
    return suffix ? [w.slice(0,-suffix.length),suffix] : [w];
  }))];
}

function search(index,options){const {query="",source="",purpose="",evidenceOnly=false,period="all",today,limit=30,offset=0}=options??{};if(!dateKey(today))throw new Error("today must be a valid YYYY-MM-DD date");if(!Number.isInteger(limit)||limit<1||limit>200||!Number.isInteger(offset)||offset<0)throw new Error("Invalid pagination");if(!["all","open","always","not_required","upcoming","closed","unknown","available"].includes(period))throw new Error("Invalid period");const terms=queryTerms(query);const full=norm(query);if(String(query).trim()&&!full)return {total:0,offset,items:[]};const results=[];for(const {row,fields} of index){if(source&&row.source?.key!==source)continue;const candidates=Array.isArray(row.purposeCandidates)?row.purposeCandidates:[];const purposeEvidence=purpose?candidates.find(c=>c.tag===purpose):null;if(purpose&&(!purposeEvidence||(evidenceOnly&&!["priority_candidate","evidence_candidate"].includes(purposeEvidence.status))))continue;const status=deadlineStatus(row.application,today);if(period!=="all"&&(period==="available"?!["open","always","not_required"].includes(status):period!==status))continue;let score=0;const matchedTerms=[];for(const term of terms){const aliases=(groups.find(g=>g.includes(term))??[]).filter(x=>x!==term);let best=0,matchType="";for(const [field,weight] of fields){if(field.includes(term)&&weight*2>best){best=weight*2;matchType="direct"}else if(aliases.some(a=>field.includes(a))&&weight>best){best=weight;matchType="related"}}if(!best)break;score+=best;matchedTerms.push({term,matchType})}if(matchedTerms.length!==terms.length)continue;if(full&&fields[0][0].includes(full))score+=8;results.push({row,score,matchedTerms,deadlineStatus:status,purposeEvidence:purposeEvidence??null})}results.sort((a,b)=>b.score-a.score||String(b.row.dates?.modified??b.row.dates?.registered??"").localeCompare(String(a.row.dates?.modified??a.row.dates?.registered??""))||a.row.id.localeCompare(b.row.id));return {total:results.length,offset,items:results.slice(offset,offset+limit)}}

// Public pages must use this entry point, not the internal preview loader.
function preparePublicIndex(doc) {
  if (doc?.mode !== "publication" || !Array.isArray(doc.data) ||
      doc.data.some(row => row?.source?.reuseStatus !== "verified")) {
    throw new Error("Public search requires a publication index with verified reuse rights");
  }
  return prepareIndex(doc);
}

export { prepareIndex, preparePublicIndex, search, deadlineStatus };
