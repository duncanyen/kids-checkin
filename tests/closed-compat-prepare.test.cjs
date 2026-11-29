const test=require('node:test'),assert=require('node:assert/strict'),path=require('node:path'),{spawnSync}=require('node:child_process');
test('closed compatibility preparation validates platform defaults, pinned revisions, invokers and feature scope',()=>{
 const r=spawnSync('python3',[path.join(__dirname,'closed-compat-prepare-tests.py')],{encoding:'utf8'});
 assert.equal(r.status,0,r.stdout+r.stderr);assert.match(r.stderr,/Ran 13 tests/);
});
