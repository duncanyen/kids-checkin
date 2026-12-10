const{test}=require('node:test'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const{MemoryDB}=require('./memory-db.cjs'),D=require('../functions/domain.cjs'),{createFarmTransactions}=require('../functions/farm-transactions.cjs');
function setup(){
 const db=new MemoryDB();let stamp=1700000000000;
 db.data.set('groups/A',{members:['alice','bob']});
 const farm={coins:10000,hens:0,hensState:[],poultryVersion:2,readyEggs:{hen:0,silkie:0,bresse:0,onagadori:0},eggsReady:0,warehouseLimit:100,cleanliness:0,coopLevel:3};
 db.data.set('groups/A/users/alice',{keep:'same',farm});db.data.set('groups/A/users/bob',{farm:structuredClone(farm)});
 const player=async()=>({uid:'profile',accountId:'alice',groupId:'A'});
 const service=createFarmTransactions({db,player,now:()=>stamp,random:()=>1,enabled:()=>true});
 const req=(action,payload={})=>({auth:{uid:'checked'},data:{action,requestId:crypto.randomUUID(),...payload}});
 const permit=()=>db.data.set('ops_farm_active/'+D.hash('profile:A'),{targetGroupId:'A',targetAccountId:'alice',harvestPermit:true,result:{outcome:'clear'}});permit();
 return{db,service,req,farm:()=>db.data.get('groups/A/users/alice').farm,clock:()=>{stamp+=6*3600000;permit();}};
}
test('canonical server purchase ignores forged prices and request replay never duplicates a chicken',async()=>{
 const f=setup(),request=f.req('tradePoultry',{breed:'araucana',quantity:1,direction:'buy',price:1,coins:999999});
 await f.service.handle(request);await f.service.handle(request);assert.equal(f.farm().coins,2000);assert.equal(f.farm().hens,1);assert.equal(f.farm().hensState[0].breed,'araucana');
 assert.equal(f.db.data.get('groups/A/users/alice').keep,'same');const before=structuredClone(f.farm());await assert.rejects(f.service.handle(f.req('tradePoultry',{breed:'araucana',quantity:1,direction:'buy'})));assert.deepEqual(f.farm(),before);
});
test('server collection and egg sale are canonical, replay safe and retain other breeds',async()=>{
 const f=setup();await f.service.handle(f.req('tradePoultry',{breed:'araucana',quantity:1,direction:'buy'}));f.clock();
 const harvest=f.req('collectEggs');await f.service.handle(harvest);await f.service.handle(harvest);assert.equal(f.farm().araucanaEggs,1);
 const sale=f.req('sellItem',{item:'araucanaEggs',quantity:1,unitPrice:999999});await f.service.handle(sale);await f.service.handle(sale);assert.equal(f.farm().coins,2160);assert.equal(f.farm().araucanaEggs,0);
 await f.service.handle(f.req('tradePoultry',{breed:'araucana',quantity:1,direction:'sell'}));assert.equal(f.farm().coins,6160);
});
test('gift egg validation and canonical award support Araucana eggs without changing card rewards',async()=>{
 assert.deepEqual(D.rewards([{kind:'eggs',breed:'araucana',amount:2}]),[{kind:'eggs',breed:'araucana',amount:2}]);
 const f=setup(),result=await D.award(f.farm(),[{kind:'eggs',breed:'araucana',amount:2}],1700000000000);assert.equal(result.araucanaEggs,2);assert.equal(f.farm().araucanaEggs,undefined);
 await assert.rejects(D.award({...f.farm(),warehouseLimit:1},[{kind:'eggs',breed:'araucana',amount:2}],1700000000000),{code:'resource-exhausted'});
});
