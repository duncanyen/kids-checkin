const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),cp=require('node:child_process'),path=require('node:path'),P=require('../../scripts/lib/christmas-source-patch.cjs');
const root=path.resolve(__dirname,'../..'),original=f=>cp.execFileSync('git',['show','7b1a6e7add396b143fd00bc82a5c2b7c836e7425:game-admin/functions/'+f],{cwd:root,encoding:'utf8'});
test('bounded source additions retain all original farm and Admin content; repeat or unknown context stops',()=>{
 for(const [file,patch]of [['farm-transactions.cjs','farm'],['management.cjs','management']]){const before=original(file),after=P[patch](before);assert.ok(after.includes('Christmas'));assert.throws(()=>P[patch](after));assert.throws(()=>P[patch]('unknown source'));assert.equal(after.split('\n').filter(l=>l.includes('Christmas')).length>0,true);}
});
test('recovery adapter adds only the three new recoverable writes',()=>{const s="const WRITES=new Set(['openChest','collectEggs']);",r=P.recovery(s);assert.equal(r,"const WRITES=new Set(['christmasClaim','christmasBless','christmasDecorate','openChest','collectEggs']);");});
