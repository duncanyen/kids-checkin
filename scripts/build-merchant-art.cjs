/** Atlas packing only; approved poses are preserved, feet share a baseline. */
const fs=require('node:fs'),path=require('node:path'),sharp=require('sharp');
async function build(source,metadata,out){
 const data=JSON.parse(fs.readFileSync(metadata));fs.mkdirSync(out,{recursive:true});const layers=[],frames={};
 for(let row=0;row<5;row++){
  const scale=138/Math.max(...data.frames[row].map(f=>f.h));
  for(let col=0;col<6;col++){
   const f=data.frames[row][col],w=Math.round(f.w*scale),h=Math.round(f.h*scale),x=col*160+Math.round((160-w)/2),y=row*160+154-h;
   layers.push({input:await sharp(source).extract({left:f.x,top:f.y,width:f.w,height:f.h}).resize(w,h).png().toBuffer(),left:x,top:y});
   frames[String(row*6+col)]={frame:{x:col*160,y:row*160,w:160,h:160},rotated:false,trimmed:false,spriteSourceSize:{x:0,y:0,w:160,h:160},sourceSize:{w:160,h:160}};
  }
 }
 await sharp({create:{width:960,height:800,channels:4,background:'#00000000'}}).composite(layers).webp({quality:90,alphaQuality:100}).toFile(path.join(out,'merchants.webp'));
 fs.writeFileSync(path.join(out,'merchants.json'),JSON.stringify({frames,meta:{image:'merchants.webp',size:{w:960,h:800},scale:'1'}}));
}
if(require.main===module)build(...process.argv.slice(2)).catch(e=>{console.error(e);process.exitCode=1;});module.exports={build};
