const test=require('node:test'),assert=require('node:assert/strict'),path=require('node:path'),{spawnSync}=require('node:child_process');
test('B1 read-only postcheck verifies new metadata and actual packaged source with all feature defaults closed',()=>{
 const r=spawnSync('python3',[path.join(__dirname,'closed-deploy-postcheck-tests.py')],{encoding:'utf8'});
 assert.equal(r.status,0,r.stdout+r.stderr);assert.match(r.stderr,/Ran 10 tests/);
});
