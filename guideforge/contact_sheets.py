"""Pure timestamp selection and labeled analysis contact sheets."""
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps


def thin_evenly(values: list[float], maximum: int) -> list[float]:
    if maximum<=0:
        return []
    if len(values)<=maximum:
        return values
    if maximum==1:
        return [values[0]]
    return [values[round(i*(len(values)-1)/(maximum-1))] for i in range(maximum)]


def select_timestamps(duration_s: float, scene_times: list[float], sample_every_sec: float, max_frames: int) -> list[float]:
    if duration_s<=0 or sample_every_sec<=0 or max_frames<2:
        raise ValueError("Positive duration/sample interval and max_frames>=2 are required")
    upper=max(0.0,duration_s-0.1)
    uniform=[0.2+i*sample_every_sec for i in range(max(1,math.ceil(duration_s/sample_every_sec))) if 0.2+i*sample_every_sec<=upper]
    times=sorted({min(upper,round(min(upper,max(0.0,t)),6)) for t in [*scene_times,*(uniform or [min(0.2,upper)])] if math.isfinite(t)})
    kept: list[float]=[]
    for timestamp in times:
        if not kept or timestamp-kept[-1]>=0.5-1e-9:
            kept.append(timestamp)
    return thin_evenly(kept,max_frames)


def sheet_layout(cols: int, rows: int, max_side: int) -> tuple[int,int,int]:
    if min(cols,rows,max_side)<=0 or max_side<max(cols,rows):
        raise ValueError("Contact sheet dimensions must fit image_max_side")
    cell=max_side//max(cols,rows)
    return cols*cell,rows*cell,cell


def build_sheets(frames: list[tuple[float,Path]], folder: Path, cols: int, rows: int, max_side: int) -> list[Path]:
    width,height,cell=sheet_layout(cols,rows,max_side)
    folder.mkdir(parents=True,exist_ok=True)
    output: list[Path]=[]
    per_sheet=cols*rows
    for start in range(0,len(frames),per_sheet):
        canvas=Image.new("RGBA",(width,height),(0,0,0,255))
        for index,(timestamp,path) in enumerate(frames[start:start+per_sheet]):
            x,y=(index%cols)*cell,(index//cols)*cell
            with Image.open(path) as image:
                fitted=ImageOps.contain(image.convert("RGB"),(cell,cell))
                canvas.paste(fitted,(x+(cell-fitted.width)//2,y+(cell-fitted.height)//2))
            overlay=Image.new("RGBA",canvas.size,(0,0,0,0))
            draw=ImageDraw.Draw(overlay)
            label=f"{timestamp:.1f}s"
            box=draw.textbbox((x+4,y+4),label)
            draw.rectangle((x,y,box[2]+4,box[3]+4),fill=(0,0,0,170))
            draw.text((x+4,y+4),label,fill="white")
            canvas=Image.alpha_composite(canvas,overlay)
        path=folder/f"sheet_{len(output)+1:02}.jpg"
        canvas.convert("RGB").save(path,quality=85)
        output.append(path)
    return output
