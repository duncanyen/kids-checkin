const test=require('node:test'),assert=require('node:assert/strict'),path=require('node:path'),{spawnSync}=require('node:child_process');
test('isolated restore farm baseline rejects production/write routes, invalid assets and incomplete evidence',()=>{
 const r=spawnSync('python3',[path.join(__dirname,'restored-farm-baseline-tests.py')],{encoding:'utf8'});
 assert.equal(r.status,0,r.stdout+r.stderr);assert.match(r.stderr,/Ran 14 tests/);
});
