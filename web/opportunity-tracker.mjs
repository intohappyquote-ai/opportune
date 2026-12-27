// Saved-opportunity status is derived from the current snapshot, not a live alert.
export const SAVED_FILTERS=['all','urgent','available','upcoming','unknown','closed','deadline-today','deadline-next3','deadline-next7','deadline-later','deadline-unknown'];
export function savedOverview(rows,saved,assess){
 const byId=new Map(rows.map(r=>[r['서비스ID'],r]));
 const items=[],missing=[];
 for(const id of saved){
  const row=byId.get(id);
  if(!row){missing.push(id);continue;}
  const a=assess(row);
  const days=Number.isInteger(a.days)&&a.days>=0?a.days:null;
  const available=['open','always','none','not_required'].includes(a.period);
  items.push({row,period:a.period,days,available,urgent:a.period==='open'&&days!==null&&days<=7});
 }
 const counts={all:items.length,urgent:0,available:0,upcoming:0,unknown:0,closed:0};
 for(const item of items){
  if(item.urgent)counts.urgent++;
  if(item.available)counts.available++;
  if(['upcoming','unknown','closed'].includes(item.period))counts[item.period]++;
 }
 const order=x=>x.urgent?0:x.available?1:x.period==='upcoming'?2:x.period==='unknown'?3:4;
 items.sort((a,b)=>order(a)-order(b)||(a.days??Infinity)-(b.days??Infinity)||String(a.row['서비스ID']).localeCompare(String(b.row['서비스ID'])));
 return {items,missing,counts};
}
export function filterSaved(overview,filter){
 if(!SAVED_FILTERS.includes(filter))throw Error('Unknown saved filter');
 if(filter.startsWith('deadline-'))return deadlineSummary(overview).buckets[filter.slice(9)];
 return overview.items.filter(x=>filter==='all'||(filter==='urgent'?x.urgent:filter==='available'?x.available:x.period===filter));
}
export function newlyRegistered(rows,seenThrough,today,registrationDay){
 if(!Number.isInteger(seenThrough)||!Number.isInteger(today)||seenThrough>today)return [];
 return rows.filter(row=>{
  const d=registrationDay(row);
  return Number.isInteger(d)&&d>seenThrough&&d<=today;
 }).sort((a,b)=>registrationDay(b)-registrationDay(a)||String(a['서비스ID']).localeCompare(String(b['서비스ID'])));
}

// Snapshot-only deadline buckets; unknown dates never imply an imminent deadline.
export function deadlineSummary(overview){
 const buckets={today:[],next3:[],next7:[],later:[],unknown:[]};
 for(const item of overview.items){
  if(item.period==='unknown'||(item.period==='open'&&item.days===null)){buckets.unknown.push(item);continue;}
  if(item.period!=='open'||!Number.isInteger(item.days)||item.days<0)continue;
  buckets[item.days===0?'today':item.days<=3?'next3':item.days<=7?'next7':'later'].push(item);
 }
 return {buckets,counts:Object.fromEntries(Object.entries(buckets).map(([k,v])=>[k,v.length])),missingCount:overview.missing.length};
}


// A usable current list is evidence of list presence, never of application closure.
// Empty, malformed or duplicate-ID lists are not evidence for bulk cleanup.
export function hasUsableOpportunitySnapshot(doc){
 if(!doc||!Array.isArray(doc.data)||doc.data.length===0||doc.totalCount!==doc.data.length)return false;
 const ids=new Set();
 for(const row of doc.data){
  const id=row?.['서비스ID'];
  if(typeof id!=='string'||!id.trim()||ids.has(id))return false;
  ids.add(id);
 }
 return true;
}
// Unknown namespaces are protected until their own source can be evaluated.
export function partitionMissingSaved(ids,{gov24=false,kstartup=false}={}){
 const absent=[],unverified=[];
 for(const id of ids){
  const verified=typeof id==='string'&&(id.startsWith('kstartup:')?kstartup===true:!id.includes(':')&&gov24===true);
  (verified?absent:unverified).push(id);
 }
 return {absent,unverified};
}
