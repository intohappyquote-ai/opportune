// Isolated UI state only. No proof of age, storage, real OAuth or server authorization.
export function createAgeEntry(notify){
 let mode='select',choice=null,mockStarted=false;
 const emit=()=>notify(Object.freeze({mode,choice,mockStarted}));
 return {
  choose(value){if(mode!=='select'||!['eligible','under'].includes(value))return false;choice=value;emit();return true},
  confirm(){if(mode!=='select'||choice===null)return false;mode=choice==='eligible'?'self-declared':'underage';emit();return true},
  beginMock(){if(mode!=='self-declared'||mockStarted)return false;mockStarted=true;emit();return true},
  reset(){mode='select';choice=null;mockStarted=false;emit()}
 };
}
