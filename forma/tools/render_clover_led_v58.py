"""Actual print support footprints: old solid plug versus new hollow contour."""
from pathlib import Path
import sys,json
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v58_perimeter_support as v

def main():
    im=Image.new('RGB',(1500,950),(20,29,35));d=ImageDraw.Draw(im)
    font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
    def text(x,y,s,n=22):d.text((x,y),s,font=font(n),fill=(225,235,237))
    def draw(section,point,color):
        mask=Image.new('L',im.size,0);md=ImageDraw.Draw(mask)
        for p in section.to_polygons():
            area=sum(p[i-1][0]*p[i][1]-p[i][0]*p[i-1][1] for i in range(len(p)))
            md.polygon([point(x,y) for x,y in p],fill=255 if area>0 else 0)
        im.paste(color,(0,0),mask)
    text(25,20,'V58 / Опора ПЕРИМЕТРА малого кармана, не его внутренности',29)
    text(25,70,'Проекции настоящей геометрии CENTER; общие крыши отсутствуют.',21)
    for col,version in enumerate([57,58]):
        o=v.load((v.EX/f'clover_keychain_led_v{version}_center_parts.forma').read_text()).scene.objects
        left=30+col*750;text(left,115,f'V{version}: '+('сплошной столбик внутри' if version==57 else 'полая опора снаружи'),25)
        point=lambda x,y:(left+340+x*26,690-y*24)
        shape=o['выемка_ножки'].manifold.translate([0,-.5,0]).project()
        draw(o['лист_верх'].manifold.project(),point,(64,83,97))
        draw(shape,point,(20,29,35))
        def native(n):return o[n].manifold.translate([-26.39,-34,-4.2]).rotate([180,0,0]).project()
        for j in range(4):draw(native(f'отрывной_столбик_0_{j}_основание'),point,(96,184,139))
        if version==57:
            draw(native('фигурный_столбик_0_основание'),point,(181,124,178))
        else:
            draw(native('контурная_опора_0_основание'),point,(75,184,215))
            for j in range(8):draw(native(f'контурная_опора_0_шейка_{j}'),point,(244,175,80))
        # Actual pocket boundary in white, to show which side the support occupies.
        for p in shape.to_polygons():d.line([point(x,y) for x,y in p]+[point(*p[0])],fill=(239,239,239),width=2)
        text(left,665,'Контакт под внутренним дном Z=3,50' if version==57 else 'Контакты под кромкой Z=3,00',21)
    text(25,735,'Белый контур — граница малого кармана. Голубой — полая опора СНАРУЖИ, жёлтый — отрывные контакты.',21)
    text(25,780,'Внутри белого контура опоры больше нет. Четыре обычных столбика разнесены, чтобы не сливаться с контуром.',20)
    text(25,835,'Сборочная геометрия, стенка LED 0,95 мм, сердца и механизм остаются как в V57.',22)
    text(25,900,'Это геометрическое изображение, не результат нарезки. Отрыв и качество PETG требуют пробной печати.',20)
    p=ROOT/'docs/images/clover_led_v58_perimeter_support.png';im.save(p);print(p)
if __name__=='__main__':main()
