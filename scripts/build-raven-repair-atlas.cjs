// Technical slicing and padded packing of the repaired imagegen sheet; no painted pixels changed.
const sharp=require('sharp'),fs=require('node:fs'),path=require('node:path');
const root=path.resolve(__dirname,'..'),source=path.join(root,'docs/art-source/raven/repaired-review.png'),out=path.join(root,'assets/farm/raven/v2');
(async()=>{
 fs.mkdirSync(out,{recursive:true});const meta=await sharp(source).metadata(),frames={},composites=[];
 if(!meta.hasAlpha)throw Error('Transparent sprite source required');
 for(let row=0;row<4;row++)for(let col=0;col<4;col++){
  const index=row*4+col,left=Math.floor(col*meta.width/4),top=Math.floor(row*meta.height/4),width=Math.floor((col+1)*meta.width/4)-left,height=Math.floor((row+1)*meta.height/4)-top;
  const input=await sharp(source).extract({left,top,width,height}).resize(224,224,{fit:'contain',background:{r:0,g:0,b:0,alpha:0}}).png().toBuffer();
  composites.push({input,left:col*256+16,top:row*256+16});
  frames[String(index)]={frame:{x:col*256,y:row*256,w:256,h:256},rotated:false,trimmed:false,spriteSourceSize:{x:0,y:0,w:256,h:256},sourceSize:{w:256,h:256}};
 }
 await sharp({create:{width:1024,height:1024,channels:4,background:{r:0,g:0,b:0,alpha:0}}}).composite(composites).png().toFile(path.join(out,'raven-sheet.png'));
 fs.writeFileSync(path.join(out,'raven-sheet.json'),JSON.stringify({frames,meta:{image:'raven-sheet.png',size:{w:1024,h:1024},scale:'1'}},null,2)+'\n');
 console.log('Packed 16 complete poses with 16px transparent gutters; no ground shadow frames.');
})().catch(e=>{console.error(e);process.exitCode=1;});
