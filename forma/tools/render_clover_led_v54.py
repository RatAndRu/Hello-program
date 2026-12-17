"""Footprints and flange silhouette comparison from exact geometry."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v54_four_supports as v

def main():
    im=Image.new('RGB',(1500,1000),(20,29,35));d=ImageDraw.Draw(im)
    font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
    def text(x,y,s,n=22,c=(225,235,237)):d.text((x,y),s,font=font(n),fill=c)
    def draw(section,point,color):
        for p in section.to_polygons():
            area=sum(p[i-1][0]*p[i][1]-p[i][0]*p[i-1][1] for i in range(len(p)))
            d.polygon([point(x,y) for x,y in p],fill=color if area>0 else (20,29,35))
    text(28,20,'V54 / Четыре стойки и расширение юбки по наклонным сторонам',29)
    text(28,65,'Геометрическая проекция CENTER. Основания опор показаны без крыш, чтобы было видно расположение.',19)
    rims=[]
    for col,version in enumerate([53,54]):
        o=v.load((v.EX/f'clover_keychain_led_v{version}_center_parts.forma').read_text()).scene.objects
        x=30+col*750;text(x,110,f'V{version}: '+('3 стойки' if version==53 else '4 стойки'),26)
        point=lambda a,b:(x+340+a*26,650-b*23)
        rim=o['кайма'].manifold.project().translate([0,-.5]);rims.append(rim)
        draw(rim,point,(74,94,106))
        for j in range(3 if version==53 else 4):
            foot=o[f'опора_0_колонна_{j}_сырой_пятка'].manifold
            foot=foot.translate([-26.39,-34,-4.2]).rotate([180,0,0])
            draw(foot.project(),point,(95,195,149))
        text(x,590,'Ближе к центру корпуса ↓',21)
    text(28,665,'Юбка: оранжевое — добавленный материал, серое — прежний контур V53',22)
    # One silhouette, oriented with central tip upwards, like the supplied picture.
    point=lambda x,y:(750+x*23,715+(y-4)*12)
    draw(rims[1],point,(243,188,79));draw(rims[0],point,(88,111,125))
    text(28,750,'До +0,20 мм по сторонам',21)
    text(28,790,'Плавное сведение к старому контуру',20)
    text(28,830,'Кончики у LED: подрезка сохранена',20)
    text(28,950,'Сборочная геометрия и положения опор; не фотография и не гарантия качества печати PETG.',19)
    p=ROOT/'docs/images/clover_led_v54_comparison.png';im.save(p);print(p)
if __name__=='__main__':main()
