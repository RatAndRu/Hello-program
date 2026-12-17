"""Actual CAD projections: fork footprint and upper stems versus the handle oval."""
from pathlib import Path
import sys
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v48_tidy_fork as g

def main():
    objects={version:g.load((g.EX/f'clover_keychain_led_v{version}_center.forma').read_text()).scene.objects for version in [47,48]}
    k=2;im=Image.new('RGB',(1600*k,850*k),(21,30,35));d=ImageDraw.Draw(im)
    font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n*k)
    d.text((30*k,20*k),'V48 / вилка внутри овального контура',font=font(30),fill='white')
    d.text((30*k,65*k),'Реальная CAD-проекция сверху; красным — прежний выход за овал.',font=font(20),fill=(176,196,203))
    for col,version in enumerate([47,48]):
        o=objects[version];cx=(400+800*col)*k;cy=435*k;s=54*k
        point=lambda x,y:(cx+x*s,cy-(y-15.4)*s)
        def paint(shape,color):
            for poly in shape.to_polygons():d.polygon([point(x,y) for x,y in poly],fill=color)
        oval=o['ручка_овал'].manifold.project().translate([0,15.4])
        fork=o['вилка'].manifold
        d.text(((35+800*col)*k,135*k),'V47 / до' if col==0 else 'V48 / после',font=font(25),fill='white')
        paint(oval,(54,106,85));paint(fork.project(),(65,132,153))
        paint(fork.slice(-3),(98,206,221))
        paint(fork.project()-oval,(232,110,90))
        for poly in oval.to_polygons():
            xy=[point(x,y) for x,y in poly];d.line(xy+[xy[0]],fill=(163,211,176),width=2*k)
        d.text(((35+800*col)*k,660*k),'Зазор под рычажок и положение вилки сохранены.',font=font(20),fill='white')
        if col==1:d.text(((35+800*col)*k,705*k),'Наружный контур вилки отступает от овала на 0.12 мм.',font=font(18),fill=(176,196,203))
    path=ROOT/'docs/images/clover_led_v48_fork.png';im.resize((1600,850),Image.Resampling.LANCZOS).save(path);print(path)
if __name__=='__main__':main()
