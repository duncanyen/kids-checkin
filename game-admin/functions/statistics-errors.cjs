const {OpsError}=require('./domain.cjs');
class StatisticsSourceError extends OpsError {
 constructor(reason,code='failed-precondition'){
  super(code,'統計來源需隔離檢查：'+reason);this.statisticsPermanent=true;this.reason=reason;
 }
}
// Only wrap synchronous source decoding/validation. Never wrap a Firestore call:
// quota, IAM, availability and transaction contention must remain retryable.
function sourceValue(fn){try{return fn();}catch(e){
 if(e.statisticsPermanent)throw e;
 if(e instanceof TypeError||e instanceof RangeError||e instanceof OpsError&&e.code==='invalid-argument')throw new StatisticsSourceError('SOURCE_INVALID','invalid-argument');
 throw e;
}}
module.exports={StatisticsSourceError,sourceValue};
