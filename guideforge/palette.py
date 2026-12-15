"""Deterministic measured colours: median-cut counts, luma filtering and RGB merging."""
import colorsys
import math
from collections import Counter
from pathlib import Path
from PIL import Image,ImageOps,ImageDraw


def extract_palette(images: list[Path]) -> list[str]:
    counts: Counter=Counter()
    for path in images:
        with Image.open(path) as opened:
            image=ImageOps.exif_transpose(opened).convert('RGB');image.thumbnail((256,256),Image.Resampling.LANCZOS);quantized=image.quantize(colors=8,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE);palette=quantized.getpalette()
            for count,index in quantized.getcolors() or []:
                rgb=tuple(palette[index*3:index*3+3]);luma=.299*rgb[0]+.587*rgb[1]+.114*rgb[2]
                if 20<=luma<=240:counts[rgb]+=count
    merged=[]
    for rgb,count in sorted(counts.items(),key=lambda item:(-item[1],item[0])):
        target=next((item for item in merged if math.dist(rgb,item[0])<40),None)
        if target:target[1]+=count
        else:merged.append([rgb,count])
    return ['#'+''.join(f'{channel:02X}' for channel in rgb) for rgb,_ in sorted(merged,key=lambda item:(-item[1],item[0]))[:5]]


def palette_colors(palette: list[str],defaults: dict | None = None) -> dict:
    if not palette:return defaults or {'primary':'#FFFFFF','accent':'#FFC400','shadow':'#000000'}
    def rgb(value: str) -> tuple:return tuple(int(value[i:i+2],16)/255 for i in (1,3,5))
    hsv={color:colorsys.rgb_to_hsv(*rgb(color)) for color in palette}
    primary=max(palette[:3],key=lambda color:hsv[color][1]);hue=hsv[primary][0]*360
    accent=next((color for color in palette if min(abs(hsv[color][0]*360-hue),360-abs(hsv[color][0]*360-hue))>=40),next((color for color in palette if color!=primary),primary))
    shadow=min(palette,key=lambda color:sum(channel*weight for channel,weight in zip(rgb(color),(.299,.587,.114))))
    return {'primary':primary,'accent':accent,'shadow':shadow}


def write_swatch(palette: list[str],path: Path) -> Path:
    colors=palette or ['#FFFFFF','#FFC400','#000000'];image=Image.new('RGB',(160*len(colors),130));draw=ImageDraw.Draw(image)
    for index,color in enumerate(colors):draw.rectangle((index*160,0,(index+1)*160,100),fill=color);draw.text((index*160+8,108),color,fill='white')
    path.parent.mkdir(parents=True,exist_ok=True);image.save(path);return path
