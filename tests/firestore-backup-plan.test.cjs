const test=require('node:test'),assert=require('node:assert/strict'),path=require('node:path'),{spawnSync}=require('node:child_process');
test('PITR backup plan stays read-only and validates snapshot, source and destination',()=>{
 const r=spawnSync('python3',[path.join(__dirname,'firestore-backup-plan-tests.py')],{encoding:'utf8'});
 assert.equal(r.status,0,r.stdout+r.stderr);assert.match(r.stderr,/Ran 7 tests/);
});
