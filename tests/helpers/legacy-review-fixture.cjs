const assert=require('node:assert/strict');
const W=require('../../game-admin/functions/weapon-repository.cjs'),D=require('../../game-admin/functions/domain.cjs'),Release=require('../../game-admin/functions/refinement-release.cjs'),Inspector=require('../../game-admin/functions/migrations/weapon-instances.cjs');
const M={W,D,Release,Inspector};
const flags={instances:true,refinement:true,combat:true,reset:false,stoneSources:true};
function fixture(){
 const original={uid:'original',groupId:'original-group',accountId:'original-account'},actors=['A','B'].map(groupId=>({uid:'actual-profile',groupId,accountId:'same-account'}));
 const config={schemaVersion:1,flags,allowlist:[original]},release={...config,revision:4,version:'release-fixture',contentHash:D.fingerprint(config)};
 const data=new Map([['ops_refinement_release/current',release],['users/actual-profile',{accountId:'same-account',role:'member',email:'DO_NOT_READ',passwordHash:'DO_NOT_READ'}]]);
 const rows=actors.map((actor,i)=>{const farm={mace:i+1,equippedWeapon:'mace',coins:12345,refinementStones:5};data.set(W.farmPath(actor),{farm,secret:'DO_NOT_READ'});data.set('groups/'+actor.groupId,{members:[actor.accountId],privateData:'DO_NOT_READ'});const inspection=Inspector.inspect(farm);return{path:W.farmPath(actor),state:'legacy',counts:inspection.counts,equippedWeapon:inspection.equippedWeapon,equippedBow:inspection.equippedBow};});
 return{data,rows,actors,expectedRelease:{version:release.version,revision:release.revision,flags,allowlistCount:1},expectedScope:W.scope(original),M};
}
const get=(v,key)=>key.split('.').reduce((a,k)=>a?.[k],v);
function project(data,fields){if(data===undefined)return;const result={};for(const key of fields){const v=get(data,key);if(v===undefined)continue;const parts=key.split('.');let at=result;for(const p of parts.slice(0,-1))at=at[p]??={};at[parts.at(-1)]=structuredClone(v);}return result;}
class Query{
 constructor(name,filters=[],fields=[],limit=Infinity){Object.assign(this,{name,filters,fields,size:limit});}
 where(...f){return new Query(this.name,[...this.filters,f],this.fields,this.size);}
 select(...fields){return new Query(this.name,this.filters,fields,this.size);}
 limit(n){return new Query(this.name,this.filters,this.fields,n);}
}
function fakeDB(data){
 const reads=[];let writes=0;
 const snap=(p,fields)=>({id:p.split('/').at(-1),ref:{path:p},exists:data.has(p),data:()=>project(data.get(p),fields),readTime:{toDate:()=>new Date('2026-12-01T12:06:06Z')}});
 const deny=()=>{writes++;throw Error('WRITE_ATTEMPTED');};
 return{reads,writes:()=>writes,doc:path=>({path}),collection:path=>new Query(path),runTransaction:async(fn,opts)=>{
  assert.deepEqual(opts,{readOnly:true});return fn({set:deny,create:deny,update:deny,delete:deny,getAll:async(...args)=>{const {fieldMask}=args.pop();assert.ok(!fieldMask.some(f=>/coins|refinementStones|password|email/.test(f)));return args.map(ref=>{reads.push({path:ref.path,fields:fieldMask});return snap(ref.path,fieldMask);});},get:async q=>{
   assert.ok(q instanceof Query);assert.ok(q.size<=2);reads.push({query:q.name,fields:q.fields});
   const paths=[...data.keys()].filter(p=>p.startsWith(q.name+'/')&&p.split('/').length===q.name.split('/').length+1&&q.filters.every(([key,op,value])=>op==='=='&&get(data.get(p),key)===value)).slice(0,q.size);
   return{docs:paths.map(p=>snap(p,q.fields))};
  }});
 }};
}
module.exports={fixture,fakeDB,M,flags};
