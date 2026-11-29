const test=require('node:test'),assert=require('node:assert/strict'),path=require('node:path'),{createRequire}=require('node:module');
const project='demo-nexus-private-farm',host=process.env.FIRESTORE_EMULATOR_HOST;
if(!/^(127\.0\.0\.1|localhost):\d+$/.test(host||'')||process.env.GOOGLE_CLOUD_PROJECT!==project||process.env.GCLOUD_PROJECT!==project)throw Error('Only explicit localhost demo Firestore permitted');
const sdk=createRequire(path.resolve(__dirname,'../../functions/package.json')),{initializeApp,deleteApp}=sdk('firebase-admin/app'),{getFirestore}=sdk('firebase-admin/firestore');let app,db;
test.before(()=>{app=initializeApp({projectId:project},'statistics-observers');db=getFirestore(app);});test.after(()=>deleteApp(app));
require('./refinement-observers.cases.cjs').cases(test,async()=>db);
test('candidate Rules deny direct client quarantine read/write, including admin client',async()=>{
 const {initializeTestEnvironment,assertFails}=sdk('@firebase/rules-unit-testing'),{doc,setDoc,getDoc}=sdk('firebase/firestore'),[hostname,port]=host.split(':'),env=await initializeTestEnvironment({projectId:project,firestore:{host:hostname,port:Number(port),rules:require('node:fs').readFileSync(path.resolve(__dirname,'../../rules/firestore.private-farm.candidate.rules'),'utf8')}});
 try{for(const c of [env.unauthenticatedContext(),env.authenticatedContext('op',{role:'admin'})]){await assertFails(getDoc(doc(c.firestore(),'ops_refinement_quarantine/example')));await assertFails(setDoc(doc(c.firestore(),'ops_refinement_quarantine/example'),{forged:true}));}}finally{await env.cleanup();}
});
