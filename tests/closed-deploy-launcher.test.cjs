const test=require('node:test'),assert=require('node:assert/strict'),path=require('node:path'),{spawnSync}=require('node:child_process');
test('approved B1 launcher keeps fixed scope, refuses drift and never retries a deployment attempt',()=>{
 const r=spawnSync('python3',[path.join(__dirname,'closed-deploy-launcher-tests.py')],{encoding:'utf8'});
 assert.equal(r.status,0,r.stdout+r.stderr);assert.match(r.stderr,/Ran 11 tests/);
});
