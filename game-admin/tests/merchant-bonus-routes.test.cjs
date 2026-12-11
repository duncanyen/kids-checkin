/** Checks the callable routing in the supplied Function archive, without loading Firebase SDKs. */
const {test}=require('node:test'),assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs'),Module=require('node:module');
const root=process.env.MERCHANT_FUNCTIONS||path.resolve(__dirname,'../functions');
test('live Admin callable routes to adminAPI and player chest operations route to FarmTransaction',async()=>{
 const filename=path.join(root,'callables.cjs'),m=new Module(filename);m.filename=filename;
 m.require=name=>{assert.equal(name,'firebase-functions/v2/https');return{onCall:(_options,handler)=>handler,HttpsError:class extends Error{constructor(code,message){super(message);this.code=code;}}};};
 m._compile(fs.readFileSync(filename,'utf8'),filename);
 const called=[],service=new Proxy({},{get:(_,key)=>async()=>{called.push(key);return key;}}),routes=m.exports.createCallables(service,{emulator:true});
 assert.equal(await routes.gameOpsAdmin({data:{action:'saveMerchantConfig'}}),'adminAPI');
 assert.equal(await routes.gameOpsFarmTransaction({data:{action:'openChest'}}),'farmTransaction');assert.deepEqual(called,['adminAPI','farmTransaction']);
 const s=fs.readFileSync(path.join(root,'service.cjs'),'utf8'),start=s.indexOf('async function adminAPI(request){'),end=s.indexOf('async function rewardCatalog()',start);
 assert.ok(start>=0&&end>start,'Admin dispatch context must be reviewed');const dispatch=s.slice(start,end);
 for(const marker of ['management.isRead(action)','management.query(action,payload)','management.isWrite(action)','management.mutate(uid,action,payload,requestId)'])assert.ok(dispatch.includes(marker),'Admin management dispatch missing: '+marker);
 assert.ok(!/farmTransaction|transactions\.|Chests\.open|deliverMerchantOrder/.test(dispatch),'Admin must not dispatch player chest operations');
});
