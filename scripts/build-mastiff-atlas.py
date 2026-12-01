"""Mechanically pack approved artwork into padded equal cells; preserve original art."""
from pathlib import Path
import json, subprocess, tempfile, re
ROOT=Path(__file__).resolve().parents[1]
def run(*args):return subprocess.check_output(['magick',*map(str,args)])
with tempfile.TemporaryDirectory(prefix='mastiff-atlas-') as temp:
    temp=Path(temp);frames=[]
    for source,rows in [('actions',5),('rest',4)]:
        image=ROOT/'docs/art-source/mastiff'/f'{source}.png'
        width,height=map(int,run('identify','-format','%w %h',image).decode().split())
        for row in range(rows):
            for col in range(4):
                x0,x1=round(col*width/4),round((col+1)*width/4)
                y0,y1=round(row*height/rows),round((row+1)*height/rows)
                part=temp/'part.png';run(image,'-crop',f'{x1-x0}x{y1-y0}+{x0}+{y0}','+repage',part)
                # Ignore nearly transparent matte fringes for bounds, retain original pixels inside crop.
                bbox=run(part,'-alpha','extract','-threshold','5%','-format','%@','info:').decode()
                crop=temp/'crop.png';run(part,'-crop',bbox,'+repage','-resize','72%',crop)
                w,h=map(int,run('identify','-format','%w %h',crop).decode().split())
                target=temp/f'{len(frames):02d}.png';run('-size','256x256','canvas:none',crop,'-geometry',f'+{(256-w)//2}+{224-h}','-composite',target);frames.append(target)
    out=ROOT/'assets/farm/guard-mastiff-sheet.png'
    run('montage',*frames,'-tile','6x6','-geometry','256x256+4+4','-background','none',out)
    metadata={'frames':{},'meta':{'image':out.name,'size':{'w':1584,'h':1584},'scale':'1'}}
    for i in range(36):metadata['frames'][str(i)]={'frame':{'x':4+(i%6)*264,'y':4+(i//6)*264,'w':256,'h':256},'rotated':False,'trimmed':False,'spriteSourceSize':{'x':0,'y':0,'w':256,'h':256},'sourceSize':{'w':256,'h':256}}
    (out.with_suffix('.json')).write_text(json.dumps(metadata,indent=2)+'\n')
    run(frames[0],'-resize','192x192','-define','webp:lossless=true',ROOT/'assets/farm/catalog/v1/guard_mastiff.webp')
