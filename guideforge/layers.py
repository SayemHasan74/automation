"""Depth-derived alpha layers and a low-resolution inpainted background."""
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

def extract_layers(image_path: Path,depth_path: Path,out_dir: Path,fg_min_area: float,fg_max_area: float) -> dict:
    with Image.open(image_path) as opened:
        rgb=np.asarray(opened.convert("RGB"))
    with Image.open(depth_path) as opened:
        depth=np.asarray(opened.convert("L").resize((rgb.shape[1],rgb.shape[0])))
    blur=cv2.GaussianBlur(depth,(5,5),0)
    threshold,_=cv2.threshold(blur,0,255,cv2.THRESH_BINARY+cv2.THRESH_OTSU)
    mask=(blur>threshold).astype(np.uint8)*255
    kernel=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(5,5))
    mask=cv2.morphologyEx(cv2.morphologyEx(mask,cv2.MORPH_OPEN,kernel),cv2.MORPH_CLOSE,kernel)
    n,labels,stats,_=cv2.connectedComponentsWithStats(mask)
    mask=np.zeros_like(mask)
    for i in range(1,n):
        if stats[i,cv2.CC_STAT_AREA]>=mask.size*0.01:
            mask[labels==i]=255
    # Fill only small enclosed holes, leaving the exterior untouched.
    n,labels,stats,_=cv2.connectedComponentsWithStats(255-mask)
    for i in range(1,n):
        x,y,w,h,area=stats[i]
        if x>0 and y>0 and x+w<mask.shape[1] and y+h<mask.shape[0] and area<mask.size*0.01:
            mask[labels==i]=255
    fraction=float(np.count_nonzero(mask))/mask.size
    if not fg_min_area<=fraction<=fg_max_area:
        return {"fg":None,"bg":None,"reason":"no clear foreground","fg_area":fraction}
    out_dir.mkdir(parents=True,exist_ok=True)
    alpha=cv2.GaussianBlur(mask,(0,0),3)
    Image.fromarray(np.dstack((rgb,alpha))).save(out_dir/"fg.png")
    dilated=cv2.dilate(mask,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(17,17)))
    size=(max(1,rgb.shape[1]//2),max(1,rgb.shape[0]//2))
    small=cv2.resize(rgb,size,interpolation=cv2.INTER_AREA)
    smallmask=cv2.resize(dilated,size,interpolation=cv2.INTER_NEAREST)
    background=cv2.inpaint(small,smallmask,5,cv2.INPAINT_TELEA)
    Image.fromarray(cv2.resize(background,(rgb.shape[1],rgb.shape[0]),interpolation=cv2.INTER_CUBIC)).save(out_dir/"bg.png")
    return {"fg":out_dir/"fg.png","bg":out_dir/"bg.png","fg_area":fraction}
