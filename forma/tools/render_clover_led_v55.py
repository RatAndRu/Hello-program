"""Actual geometry section of the independent post and contact neck."""
from pathlib import Path
import sys,json
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v55_direct_posts as v

def main():
    o=v.load((v.EX/'clover_keychain_led_v55_center_parts.forma').read_text()).scene.objects
    rec=json.loads((ROOT/'docs/clover_led_v55_center_posts.json').read_text())[0]
    x,y=rec['bed_xy'];name='отрывной_столбик_0_0'
    post=o[name].manifold;neck=o[name+'_шейка'].manifold
    body=o['на_столе_body_face_on_bed'].manifold-v.m.Manifold.batch_boolean([o[f'отрывной_столбик_{i}_{j}'].manifold for i in range(4) for j in range(4)],v.m.OpType.Add)
    im=Image.new('RGB',(1300,730),(20,29,35));d=ImageDraw.Draw(im)
    font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
    def text(x,y,s,n=22,c=(225,235,237)):d.text((x,y),s,font=font(n),fill=c)
    def draw(solid,point,color,window):
        s=solid.translate([-x,-y,0]).rotate([90,0,0]).slice(0)^window
        for p in s.to_polygons():
            a=sum(p[i-1][0]*p[i][1]-p[i][0]*p[i-1][1] for i in range(len(p)))
            d.polygon([point(a,b) for a,b in p],fill=color if a>0 else (20,29,35))
    text(25,18,'V55 / Отдельные столбики без общей крыши',30)
    text(25,65,'Точное сечение одного столбика в печатной ориентации. Зелёный — корпус, жёлтый — опора.',21)
    window=v.m.CrossSection.square([6,3.8]).translate([-3,-3.8])
    point=lambda a,b:(360+a*110,600+b*110)
    draw(body,point,(79,165,127),window);draw(post,point,(223,185,98),window);draw(neck,point,(247,132,70),window)
    d.line((55,600,670,600),fill=(156,179,187),width=2)
    text(70,620,'Основание Ø4,20 мм / ствол Ø2,00 мм',20)
    text(760,160,'Контакт напрямую с корпусом',23)
    text(760,215,'Шейка: 0,40 × 0,40 мм',23)
    text(760,260,'Свободная высота: 0,20 мм',22)
    text(760,305,'Сужение перед шейкой',22)
    text(760,370,'По 4 отдельных столбика',23)
    text(760,410,'на каждый карман — 16 всего',22)
    text(760,470,'Без крыш, площадок и перемычек',21)
    text(25,685,'0,02 мм — только заход в корпус для объединения сетки. Лёгкость отрыва PETG требует пробной печати.',19)
    p=ROOT/'docs/images/clover_led_v55_direct_post.png';im.save(p);print(p)
if __name__=='__main__':main()
