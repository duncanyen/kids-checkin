const test=require('node:test'),assert=require('node:assert/strict');
const sdk=require('../scripts/firebase-admin-sdk.cjs'),B=require('../scripts/review-second-batch-adc-bridge.cjs');
const authRequire=require('node:module').createRequire(sdk.resolve('firebase-admin/app'));
const {GoogleAuth,OAuth2Client,UserRefreshClient}=authRequire('google-auth-library');
test('reproduces refresh_token on empty OAuth response without cloud access',async()=>{
 const client=new UserRefreshClient({clientId:'offline',clientSecret:'placeholder',refreshToken:'placeholder'});client.transporter={request:async()=>({data:''})};
 await assert.rejects(client.getRequestHeaders(),/Cannot create property 'refresh_token' on string ''/);
});
test('bridge uses the existing ADC provider for both initial and refreshed headers, preserving quota and principal',async()=>{
 let calls=0;const credential={getAccessToken:async()=>({access_token:'offline-ADC-token-'+(++calls),expires_in:3600})};
 const b=await B.createADCBridge({credential,GoogleAuth,OAuth2Client});assert.equal(calls,1);assert.equal(b.initialToken.access_token,'offline-ADC-token-1');
 const client=await b.auth.getClient();assert.equal(client,b.client);assert.ok(!(client instanceof UserRefreshClient));
 const first=await client.getRequestHeaders('https://firestore.googleapis.com/');assert.equal(first.authorization,'Bearer offline-ADC-token-1');assert.equal(first['x-goog-user-project'],'homebasedb');assert.equal(calls,1);
 client.setCredentials({access_token:'expired-offline',expiry_date:Date.now()-1000});const next=await client.getRequestHeaders('https://firestore.googleapis.com/');assert.equal(next.authorization,'Bearer offline-ADC-token-2');assert.equal(calls,2);
});
test('actual Firestore gRPC metadata uses the bridged ADC without a second user refresh client',async()=>{
 const {initializeApp,deleteApp,applicationDefault}=sdk('firebase-admin/app'),{getFirestore}=sdk('firebase-admin/firestore');let calls=0;
 const bridge=await B.createADCBridge({credential:{getAccessToken:async()=>{calls++;return{access_token:'offline-firestore-token',expires_in:3600};}},GoogleAuth,OAuth2Client});
 const app=initializeApp({projectId:'demo-nexus-adc-bridge-test',credential:applicationDefault()},'bridge-test-'+Date.now()),db=getFirestore(app);db.settings({auth:bridge.auth});
 try{await db._clientPool.run('offline-auth-test',false,async gapic=>{
  assert.equal(gapic.auth,bridge.auth);assert.equal(await gapic.auth.getClient(),bridge.client);
  const channel=await gapic._gaxGrpc._getCredentials({}),metadata=await channel.callCredentials.generateMetadata({service_url:'https://firestore.googleapis.com/'});
  assert.deepEqual(metadata.get('authorization'),['Bearer offline-firestore-token']);assert.deepEqual(metadata.get('x-goog-user-project'),['homebasedb']);
 });assert.equal(calls,1);}finally{await deleteApp(app);}
});
test('malformed/empty/expired token results fail closed without writing credentials or using a gcloud fallback',async()=>{
 for(const token of ['',null,{access_token:'',expires_in:3600},{access_token:'offline',expires_in:0},{access_token:'offline',expires_in:Infinity},{access_token:'offline',expires_in:90000}]){
  await assert.rejects(B.createADCBridge({credential:{getAccessToken:async()=>token},GoogleAuth,OAuth2Client}),/ADC_TOKEN_INVALID/);
 }
});
test('command has only read-only arguments; migration/resume/approval operations cannot be requested',async()=>{
 for(const args of [[],['--operation','migrate'],['--prepared-dir','/tmp','--output','/tmp/new','--operation','migrate'],['--prepared-dir','/tmp','--operation','resume']]){
  assert.throws(()=>B.argumentsFor(args),/READ_ONLY_ARGUMENTS_REQUIRED/);await assert.rejects(B.main(args),/READ_ONLY_ARGUMENTS_REQUIRED/);
 }
 const args=B.argumentsFor(['--prepared-dir','/tmp','--output','/tmp/bridge-new-output']);assert.equal(args.dir,'/tmp');assert.equal(args.out,'/tmp/bridge-new-output');
});
test('changed prepared source manifest rejects before loading SDK, credentials or creating output',async()=>{
 const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),root=fs.mkdtempSync(path.join(os.tmpdir(),'nexus-adc-bridge-guard.')),dir=path.join(root,'prepared'),out=path.join(root,'review');fs.mkdirSync(dir);
 fs.writeFileSync(path.join(dir,'operation.private.json'),JSON.stringify({mode:'SECOND_BATCH_WRITE_READY',project:'homebasedb',database:'(default)',sourceSha256:Object.fromEntries(Array.from({length:15},(_,i)=>['scripts/untrusted-'+i+'.cjs','a'.repeat(64)]))}));
 try{await assert.rejects(B.main(['--prepared-dir',dir,'--output',out]),/FIXED_ORIGINAL_SOURCE_MANIFEST_REQUIRED/);assert.equal(fs.existsSync(out),false);}finally{fs.rmSync(root,{recursive:true,force:true});}
});
