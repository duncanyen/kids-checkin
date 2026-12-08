const playtimeRequest=(service,request)=>service.announcements({...request,data:{...request.data,action:'playtimeHeartbeat'}});
const test=require('node:test'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {MemoryDB}=require('./memory-db.cjs'),{createPlaytime,dayKey,status}=require('../functions/playtime.cjs');
function fixture(start=Date.parse('2026-12-08T12:00:00+08:00')){const db=new MemoryDB();let stamp=start,allowed=true;const player=async r=>{if(!allowed)throw Object.assign(Error('blocked'),{code:'permission-denied'});return{uid:r.auth.uid,accountId:'alice',groupId:r.data.groupId,name:'Alice'};};const api=createPlaytime({db,now:()=>stamp,player});const req=(sessionId,seq,elapsedMs,rest={},groupId='A',uid='profile-1')=>({auth:{uid},data:{groupId,sessionId,seq,elapsedMs,lastInputMs:elapsedMs,state:'active',foreground:elapsedMs?[[Math.max(0,elapsedMs-60000),elapsedMs]]:[],active:elapsedMs?[[Math.max(0,elapsedMs-60000),elapsedMs]]:[],...rest}});return{db,api,req,advance:ms=>stamp+=ms,time:()=>stamp,block:()=>allowed=false};}
test('concurrent devices and groups union intervals, distinct profiles remain separate; receipt replay never doubles time',async()=>{
 const f=fixture(),a=crypto.randomUUID(),b=crypto.randomUUID();await f.api.handle(f.req(a,0,0));await f.api.handle(f.req(b,0,0,{},'B'));f.advance(60000);
 await Promise.all([f.api.handle(f.req(a,1,60000)),f.api.handle(f.req(b,1,60000,{},'B'))]);await f.api.handle(f.req(a,1,60000));
 const report=await f.api.report({startDay:'2026-12-08',endDay:'2026-12-08'});assert.equal(report.rows.length,2);for(const row of report.rows){assert.equal(row.activeMs,60000);assert.equal(row.profileActiveMs,60000);assert.equal(row.status,'active');}
 const c=crypto.randomUUID();await f.api.handle(f.req(c,0,0,{},'A','profile-2'));f.advance(60000);await f.api.handle(f.req(c,1,60000,{},'A','profile-2'));assert.equal((await f.api.report()).rows.filter(r=>r.profileId==='profile-2')[0].activeMs,60000);
});
test('midnight splits by Taipei day; idle and background are excluded; stale presence never adds inferred time',async()=>{
 const f=fixture(Date.parse('2026-12-08T23:59:30+08:00')),id=crypto.randomUUID();await f.api.handle(f.req(id,0,0));f.advance(60000);await f.api.handle(f.req(id,1,60000));
 const r=await f.api.report({startDay:'2026-12-08',endDay:'2026-12-09'});assert.deepEqual(r.rows[0].history.map(d=>d.activeMs),[30000,30000]);
 f.advance(180000);await f.api.handle(f.req(id,2,240000,{lastInputMs:0,state:'idle',foreground:[[60000,240000]],active:[[60000,180000]]}));
 f.advance(60000);await f.api.handle(f.req(id,3,300000,{lastInputMs:0,state:'background',foreground:[],active:[]}));const before=(await f.api.report()).rows[0].activeMs;f.advance(160000);const after=(await f.api.report()).rows[0];assert.equal(after.activeMs,before);assert.equal(after.status,'offline');assert.equal((await f.api.sessions({scope:after.scope})).rows[0].endReason,'heartbeat-timeout');
});
test('late buffered packets capped at 90s and server now; forged future and inconsistent intervals rejected',async()=>{
 const f=fixture(),id=crypto.randomUUID();await f.api.handle(f.req(id,0,0));f.advance(600000);await f.api.handle(f.req(id,1,600000,{foreground:[[0,600000]],active:[[0,600000]]}));assert.equal((await f.api.report()).rows[0].activeMs,90000);
 await assert.rejects(f.api.handle(f.req(id,2,800000)),{code:'invalid-argument'});
 await assert.rejects(f.api.handle(f.req(id,2,600000,{foreground:[],active:[[590000,600000]]})),{code:'invalid-argument'});
 await assert.rejects(f.api.handle(f.req(id,3,600000)),{code:'failed-precondition'});
});
test('idle bounds, identity revocation and foreign session scope enforced without touching gameplay documents',async()=>{
 const f=fixture(),id=crypto.randomUUID();await f.api.handle(f.req(id,0,0));f.advance(240000);
 await assert.rejects(f.api.handle(f.req(id,1,240000,{lastInputMs:0})),{code:'invalid-argument'});
 await assert.rejects(f.api.handle(f.req(id,1,60000,{},'B')),{code:'failed-precondition'});
 f.block();await assert.rejects(f.api.handle(f.req(id,1,60000)),{code:'permission-denied'});
 assert.ok([...f.db.data.keys()].every(k=>k.startsWith('ops_playtime_')));
});
test('query bounds, pagination and profile-level active status across devices',async()=>{
 const f=fixture(),a=crypto.randomUUID(),b=crypto.randomUUID();await f.api.handle(f.req(a,0,0));await f.api.handle(f.req(b,0,0,{},'B'));const first=await f.api.report({pageSize:1});assert.equal(first.rows.length,1);assert.ok(first.nextCursor);const second=await f.api.report({pageSize:1,cursor:first.nextCursor});assert.equal(second.rows.length,1);assert.notEqual(first.rows[0].scope,second.rows[0].scope);
 await assert.rejects(f.api.report({startDay:'2026-02-30'}),{code:'invalid-argument'});await assert.rejects(f.api.report({startDay:'2026-01-01',endDay:'2026-12-08'}),{code:'invalid-argument'});
 assert.equal(status({a:{state:'active',groupId:'A',lastSeenAt:1000},b:{state:'background',groupId:'A',lastSeenAt:1100}},1200,'A'),'active');assert.equal(dayKey(Date.parse('2026-12-08T16:00:00Z')),'2026-12-09');
});

test('real service entry rechecks player membership, disabled accounts and current Admin claims',async()=>{
 const {fixture:serviceFixture}=require('./fixture.cjs'),{createService}=require('../functions/service.cjs');const f=await serviceFixture();const id=crypto.randomUUID(),request={...f.request(),data:{groupId:'A',sessionId:id,seq:0,elapsedMs:0,lastInputMs:0,foreground:[],active:[],state:'active'}};
 await playtimeRequest(f.service,request);f.clock(f.now()+60000);await playtimeRequest(f.service,{...request,data:{...request.data,seq:1,elapsedMs:60000,lastInputMs:60000,foreground:[[0,60000]],active:[[0,60000]]}});
 const r=await f.admin('playtimeReport');assert.equal(r.rows[0].activeMs,60000);await assert.rejects(f.service.adminAPI({auth:request.auth,data:{action:'playtimeReport'}}),{code:'permission-denied'});
 await f.db.doc('groups/A').set({members:[]});await assert.rejects(playtimeRequest(f.service,request),{code:'permission-denied'});
 const disabled=createService({db:f.db,auth:{getUser:async()=>({disabled:true})}});await assert.rejects(playtimeRequest(disabled,request),{code:'permission-denied'});
 f.revoke();await assert.rejects(f.admin('playtimeReport'),{code:'permission-denied'});
});
