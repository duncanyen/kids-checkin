const assert=require('node:assert/strict'),crypto=require('node:crypto'),D=require('../functions/domain.cjs'),{fixture}=require('./helpers/compatibility-security-fixture.cjs');
function register(test,db){for(const protocol of [4,5])test(`V${protocol}: visible entry attacks work before arrival; pre-start spoof and expiry rejected`,async()=>{
 const f=await fixture({db,refined:protocol===5}),b=await f.begin(protocol),before=await f.farm(),session=await f.session();
 f.clock.stamp=b.startedAt-1;const id=crypto.randomUUID();await assert.rejects(f.attack(b,1,{approachEndsAt:0,serverNow:b.approachEndsAt},id),e=>e.code==='failed-precondition'&&/尚未開始/.test(e.message));assert.equal((await f.db.doc('ops_farm_transactions/'+D.hash(f.actor.uid+':'+id)).get()).exists,false);assert.deepEqual(await f.farm(),before);assert.deepEqual(await f.session(),session);
 f.clock.stamp=b.startedAt+500;assert.ok(f.clock.stamp<b.approachEndsAt);const r=await f.attack(b,1);assert.ok(r.health<b.health);assert.equal((await f.farm()).gorillaFangs||0,0);f.clock.stamp=b.deadline;await assert.rejects(f.attack(await f.session(),1),{code:'deadline-exceeded'});
 });
 test('all nine battle windows allow entry time without changing route/arrival metadata',async()=>{const {CONFIG}=require('../functions/farm-combat.cjs'),M=await import('../../js/farm/combat-damage.js');for(const [kind,c]of Object.entries(CONFIG)){const b={startedAt:100000,approachEndsAt:100000+c.flightMs,deadline:100000+c.durationMs};assert.equal(M.battleAttackAvailable(b,99999),false,kind);assert.equal(M.battleAttackAvailable(b,100000),true,kind);assert.equal(M.battleAttackAvailable(b,b.approachEndsAt),true,kind);assert.equal(M.battleAttackAvailable(b,b.deadline),false,kind);}});
}
module.exports={register};
