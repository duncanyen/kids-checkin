const test=require('node:test'),assert=require('node:assert/strict'),path=require('node:path'),{spawnSync}=require('node:child_process');
test('additive production index preparation: preserve indexes, stale plan guard, GET-only plan and READY',()=>{
 const r=spawnSync('python3',[path.join(__dirname,'refinement-index-preparation-tests.py')],{encoding:'utf8'});
 assert.equal(r.status,0,r.stdout+r.stderr);assert.match(r.stderr,/Ran 12 tests/);
});
