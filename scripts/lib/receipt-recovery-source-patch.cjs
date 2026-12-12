/** Add only missing merchant receipt actions; preserve ownership, fingerprints and unknown semantics. */
const BEFORE="const WRITES=new Set(['christmasClaim','christmasBless','christmasDecorate','mergeCards',";
const AFTER="const WRITES=new Set(['acceptMerchantOrder','deliverMerchantOrder','christmasClaim','christmasBless','christmasDecorate','mergeCards',";
function recovery(source){if(source.includes(AFTER))throw Error('MERCHANT_RECOVERY_ALREADY_PATCHED');if(source.split(BEFORE).length!==2)throw Error('RECEIPT_RECOVERY_SOURCE_REVIEW_REQUIRED');return source.replace(BEFORE,AFTER);}
module.exports={BEFORE,AFTER,recovery};
