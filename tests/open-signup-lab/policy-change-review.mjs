// Review-only change classification. Never grants production authorization.
const rules=Object.freeze({
 editorial:'notice-only',
 privacy_notice:'notice-only',
 material_terms:'legal-review',
 new_processing_purpose:'legal-review',
 transfer_change:'legal-review'
});
export function reviewPolicyChange(change){
 if(!change||!Object.hasOwn(rules,change.kind)||change.reviewed!==true||typeof change.evidence!=='string'||!change.evidence.trim())return {action:'hold',requiresReview:true};
 const action=rules[change.kind];
 return {action,requiresReview:action==='legal-review'};
}
// A legal reviewer must decide the actual basis and whether consent is necessary.
// This classification cannot override existing server write restrictions.
