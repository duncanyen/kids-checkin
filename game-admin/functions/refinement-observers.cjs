const D=require('./domain.cjs'),{StatisticsSourceError,sourceValue}=require('./statistics-errors.cjs');
function clock(value){return sourceValue(()=>{
 if(typeof value!=='string'||!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?Z$/.test(value)||!Number.isFinite(Date.parse(value)))throw new StatisticsSourceError('EVENT_TIME_INVALID');
 const base=value.slice(0,19);if(new Date(Date.parse(value)).toISOString().slice(0,19)!==base)throw new StatisticsSourceError('EVENT_TIME_INVALID');
 return base+'.'+(value.match(/\.(\d+)Z$/)?.[1]||'').padEnd(9,'0')+'Z';
});}
function eventClock(event){return sourceValue(()=>{const stamp=event.data?.after?.exists&&event.data.after.updateTime;
 if(stamp&&Number.isInteger(stamp.seconds)&&Number.isInteger(stamp.nanoseconds))return clock(new Date(stamp.seconds*1000).toISOString().slice(0,19)+'.'+String(stamp.nanoseconds).padStart(9,'0')+'Z');
 return clock(event.time||new Date(stamp?.toMillis()).toISOString());});
}
function createObserverRunner({db,enabled=()=>false,logger={error(){}},now=Date.now}){
 async function quarantine(name,event,error){
  const path=event.data?.after?.ref?.path||event.data?.before?.ref?.path||null;
  const key=D.hash(JSON.stringify([name,event.id||null,path])),ref=db.doc('ops_refinement_quarantine/'+key);
  const result=await db.runTransaction(async t=>{
   const prior=await t.get(ref);if(prior.exists)return{quarantined:true,replayed:true,id:key};
   // Never retain raw player/receipt payloads, exception messages, tokens or stacks.
   t.create(ref,{observer:name,eventId:event.id||null,sourcePath:path,reason:error.reason,
    errorCode:error.code,status:'open',alertState:'pending',createdAt:now()});
   return{quarantined:true,replayed:false,id:key};
  });
  if(!result.replayed)logger.error('REFINEMENT_STATISTICS_QUARANTINED',{
   observer:name,quarantineId:key,reason:error.reason,alertType:'statistics-permanent-source-error'});
  return result;
 }
 async function run(name,event,handler,{deletes=false}={}){
  // Zero statistics document reads/writes while paused. Function delivery can still be billed.
  if(enabled()!==true)return{paused:true};
  if(!event.data?.after?.exists&&!(deletes&&event.data?.before?.exists))return{ignored:true};
  try{return await handler(event);}catch(error){
   if(!error.statisticsPermanent)throw error;
   // If quarantine storage fails, throw; never acknowledge a lost diagnostic.
   return quarantine(name,event,error);
  }
 }
 return{run};
}
module.exports={createObserverRunner,eventClock,clock};
