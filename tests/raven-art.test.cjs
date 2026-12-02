const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),sharp=require('sharp');
const root=path.resolve(__dirname,'..');
test('repaired raven atlas contains 16 complete padded alpha cells and valid runtime mappings',async()=>{
 const folder=path.join(root,'assets/farm/raven/v2'),atlas=JSON.parse(fs.readFileSync(path.join(folder,'raven-sheet.json'))),{data,info}=await sharp(path.join(folder,'raven-sheet.png')).raw().toBuffer({resolveWithObject:true});
 assert.equal(info.channels,4);assert.equal(info.width,1024);assert.equal(info.height,1024);assert.equal(Object.keys(atlas.frames).length,16);
 for(const entry of Object.values(atlas.frames)){
  const{x,y,w,h}=entry.frame;assert.equal(w,256);assert.equal(h,256);let opaque=0;
  for(let dy=0;dy<h;dy++)for(let dx=0;dx<w;dx++){const alpha=data[((y+dy)*info.width+x+dx)*4+3];if(dx<16||dy<16||dx>=240||dy>=240)assert.equal(alpha,0,'transparent gutters prevent adjacent-pose artifacts');if(alpha>200)opaque++;}
  assert.ok(opaque>1000,'every cell contains a full character pose');
 }
 const source=fs.readFileSync(path.join(root,'js/farm/raven.js'),'utf8');assert.ok(!source.includes('this.shadow'));assert.ok(!source.includes('this.clones'));assert.ok(source.includes("['dead',12,0]"));
 assert.ok(fs.readFileSync(path.join(root,'js/farm/battle-reward.js'),'utf8').includes('raven:{stunnedFrame:15'));
});
