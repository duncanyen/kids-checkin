// Technical slicing/packing of approved imagegen art. No painted pixels are changed.
const sharp=require('sharp'),fs=require('node:fs'),path=require('node:path');
const root=path.resolve(__dirname,'..'),out=path.join(root,'assets/farm/raven/v1');
(async()=>{fs.mkdirSync(out,{recursive:true});let index=0;const composites=[],frames={};
 for(const [name,rows]of[['flight-review.png',4],['combat-review.png',5]]){
  const file=path.join(root,'docs/art-source/raven',name),meta=await sharp(file).metadata();
  for(let row=0;row<rows;row++)for(let col=0;col<4;col++){
   const left=Math.floor(col*meta.width/4),top=Math.floor(row*meta.height/rows),width=Math.floor((col+1)*meta.width/4)-left,height=Math.floor((row+1)*meta.height/rows)-top;
   const input=await sharp(file).extract({left,top,width,height}).resize(256,256,{fit:'contain',background:{r:0,g:0,b:0,alpha:0}}).png().toBuffer(),x=index%8*256,y=Math.floor(index/8)*256;
   composites.push({input,left:x,top:y});frames[String(index)]={frame:{x,y,w:256,h:256},rotated:false,trimmed:false,spriteSourceSize:{x:0,y:0,w:256,h:256},sourceSize:{w:256,h:256}};index++;
  }
 }
 await sharp({create:{width:2048,height:1280,channels:4,background:{r:0,g:0,b:0,alpha:0}}}).composite(composites).png().toFile(path.join(out,'raven-sheet.png'));
 fs.writeFileSync(path.join(out,'raven-sheet.json'),JSON.stringify({frames,meta:{image:'raven-sheet.png',size:{w:2048,h:1280},scale:'1'}},null,2)+'\n');
 const source=path.join(root,'docs/art-source/raven/control-review.png'),m=await sharp(source).metadata();
 for(const [col,name]of['melee-button','bow-button','moonstone'].entries()){
  const left=Math.floor(col*m.width/3),width=Math.floor((col+1)*m.width/3)-left;
  await sharp(source).extract({left,top:0,width,height:m.height}).resize(192,192,{fit:'contain',background:{r:0,g:0,b:0,alpha:0}}).png().toFile(path.join(out,name+'.png'));
 }
 console.log('Packed 36 approved raven keyframes and 3 UI/item assets');
})().catch(e=>{console.error(e);process.exitCode=1;});
