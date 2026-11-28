const test=require('node:test'),assert=require('node:assert/strict'),path=require('node:path'),{spawnSync}=require('node:child_process');
test('closed release preparation rejects source drift, enabled gates and unsafe environment',()=>{
 const r=spawnSync('python3',[path.join(__dirname,'closed-release-preflight-tests.py')],{encoding:'utf8'});
 assert.equal(r.status,0,r.stdout+r.stderr);assert.match(r.stderr,/Ran 6 tests/);
});
