const test=require('node:test'),assert=require('node:assert/strict'),path=require('node:path'),{spawnSync}=require('node:child_process');
test('closed deployment source archive pins generations, bounds service scope and redacts env secrets',()=>{
 const r=spawnSync('python3',[path.join(__dirname,'closed-source-archive-tests.py')],{encoding:'utf8'});
 assert.equal(r.status,0,r.stdout+r.stderr);assert.match(r.stderr,/Ran 8 tests/);
});
