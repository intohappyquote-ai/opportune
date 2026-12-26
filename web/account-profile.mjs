import {cloudInterests} from './account-interests.mjs';
const allowedTraits=['JA0320','JA0326','JA0327','JA1101','JA1102','JA0404','JA0412'];
const one=(v,list)=>list.includes(v)?v:'';
const regions={"강원특별자치도":["강릉시","고성군","동해시","삼척시","속초시","양구군","양양군","영월군","원주시","인제군","정선군","철원군","춘천시","태백시","평창군","홍천군","화천군","횡성군"],"경기도":["가평군","고양시","과천시","광명시","광주시","구리시","군포시","김포시","남양주시","동두천시","부천시","성남시","수원시","시흥시","안산시","안성시","안양시","양주시","양평군","여주시","연천군","오산시","용인시","의왕시","의정부시","이천시","파주시","평택시","포천시","하남시","화성시"],"경상남도":["거제시","거창군","고성군","김해시","남해군","밀양시","사천시","산청군","양산시","의령군","진주시","창녕군","창원시","통영시","하동군","함안군","함양군","합천군"],"경상북도":["경산시","경주시","고령군","구미시","김천시","문경시","봉화군","상주시","성주군","안동시","영덕군","영양군","영주시","영천시","예천군","울릉군","울진군","의성군","청도군","청송군","칠곡군","포항시"],"대구광역시":["군위군","남구","달서구","달성군","동구","북구","서구","수성구","중구"],"대전광역시":["대덕구","동구","서구","유성구","중구"],"부산광역시":["강서구","금정구","기장군","남구","동구","동래구","부산진구","북구","사상구","사하구","서구","수영구","연제구","영도구","중구","해운대구"],"서울특별시":["강남구","강동구","강북구","강서구","관악구","광진구","구로구","금천구","노원구","도봉구","동대문구","동작구","마포구","서대문구","서초구","성동구","성북구","송파구","양천구","영등포구","용산구","은평구","종로구","중구","중랑구"],"세종특별자치시":[],"울산광역시":["남구","동구","북구","울주군","중구"],"인천광역시":["강화군","검단구","계양구","남동구","미추홀구","부평구","서해구","연수구","영종구","옹진군","제물포구"],"전남광주통합특별시":["강진군","고흥군","곡성군","광산구","광양시","구례군","나주시","남구","담양군","동구","목포시","무안군","보성군","북구","서구","순천시","신안군","여수시","영광군","영암군","완도군","장성군","장흥군","진도군","함평군","해남군","화순군"],"전북특별자치도":["고창군","군산시","김제시","남원시","무주군","부안군","순창군","완주군","익산시","임실군","장수군","전주시","정읍시","진안군"],"제주특별자치도":[],"충청남도":["계룡시","공주시","금산군","논산시","당진시","보령시","부여군","서산시","서천군","아산시","예산군","천안시","청양군","태안군","홍성군"],"충청북도":["괴산군","단양군","보은군","영동군","옥천군","음성군","제천시","증평군","진천군","청주시","충주시"]};
export function normalizeProfile(p={}){
 const province=typeof p.province==='string'&&Object.hasOwn(regions,p.province)?p.province:'';
 return {age:Number.isInteger(p.age)&&p.age>=0&&p.age<=120?p.age:null,
 gender:one(p.gender,['JA0101','JA0102']),income:one(p.income,['JA0201','JA0202','JA0203','JA0204','JA0205']),
 province,district:province&&regions[province].includes(p.district)?p.district:'',traits:Array.isArray(p.traits)?[...new Set(p.traits.filter(v=>allowedTraits.includes(v)))]:[],
 interests:cloudInterests(p.interests),seen_through:Number.isInteger(p.seen_through)&&p.seen_through>=0&&p.seen_through<=100000?p.seen_through:null};
}
export function createProfileSync(client,notify){
 let owner=null,epoch=0,busy=false,mode='guest',value=normalizeProfile(),exists=false;
 const emit=()=>notify({mode,busy,value:structuredClone(value),exists});
 const active=(e,u)=>e===epoch&&u===owner;
 async function verify(u){const {data,error}=await client.auth.getUser();if(error||data?.user?.id!==u)throw Error('Identity changed')}
 async function read(u){const {data,error}=await client.from('account_interests').select('age,gender,income,province,district,traits,interests,seen_through').eq('user_id',u).maybeSingle();if(error)throw Error('Read failed');return {exists:data!=null,value:normalizeProfile(data||{})}}
 function clear(next='guest'){++epoch;owner=null;busy=false;mode=next;value=normalizeProfile();exists=false;emit()}
 async function connect(u,force=false){
  if(!u){clear();return}
  if(owner===u&&(busy||(!force&&mode==='ready')))return;
  const e=++epoch;owner=u;busy=true;mode='loading';value=normalizeProfile();exists=false;emit();
  try{await verify(u);const r=await read(u);if(active(e,u)){value=r.value;exists=r.exists;mode='ready'}}
  catch{if(active(e,u))mode='error'}
  finally{if(active(e,u)){busy=false;emit()}}
 }
 async function write(p,kind='profile'){
  if(!owner||busy||mode!=='ready')return false;
  const u=owner,e=epoch;busy=true;emit();
  try{await verify(u);if(!active(e,u))return false;
   const table=client.from('account_interests');
   let result;
   if(kind==='delete')result=await table.delete().eq('user_id',u);
   else if(kind==='seen')result=await table.upsert({user_id:u,seen_through:normalizeProfile(p).seen_through},{onConflict:'user_id',defaultToNull:false});
   else{const payload=normalizeProfile(p);delete payload.seen_through;result=await table.upsert({user_id:u,...payload},{onConflict:'user_id',defaultToNull:false})}
   if(result.error)throw Error('Write failed');
   const r=await read(u);if(!active(e,u))return false;
   if(kind==='delete'&&r.exists)throw Error('Profile deletion not confirmed');
   value=r.value;exists=r.exists;return true;
  }catch{if(active(e,u)){mode='error';value=normalizeProfile();exists=false}return false}
  finally{if(active(e,u)){busy=false;emit()}}
 }
 return {connect,clear,write,reload(){if(owner&&!busy)return connect(owner,true)}};
}
