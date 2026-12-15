"""Rebuild the approved lime logo mark as local install icons."""
from pathlib import Path
from PIL import Image,ImageDraw

def main() -> None:
    folder=Path(__file__).resolve().parents[1]/'web/icons';folder.mkdir(parents=True,exist_ok=True)
    for size in (192,512):
        image=Image.new('RGB',(size,size),'#0d0e11');draw=ImageDraw.Draw(image)
        draw.rounded_rectangle((size*.2,size*.2,size*.8,size*.8),radius=size*.24,fill='#c8ff3e')
        draw.rectangle((size*.2,size*.2,size*.44,size*.44),fill='#c8ff3e');draw.rectangle((size*.56,size*.56,size*.8,size*.8),fill='#c8ff3e')
        image.save(folder/f'icon-{size}.png')
    (folder/'icon.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect width="100" height="100" fill="#0d0e11"/><path d="M20 20H50Q80 20 80 50V80H50Q20 80 20 50Z" fill="#c8ff3e"/></svg>',encoding='utf-8')

if __name__=='__main__':main()
