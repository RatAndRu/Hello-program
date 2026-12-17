"""Exact projected footprints and lid sections, not a print simulation."""
from pathlib import Path
import sys
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v56_pocket_ramp as v

def main():
    im=Image.new('RGB',(1500,1000),(20,29,35));d=ImageDraw.Draw(im)
    font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
    def text(x,y,s,n=22):d.text((x,y),s,font=font(n),fill=(225,235,237))
    def draw(section,point,color):
        for p in section.to_polygons():
            a=sum(p[i-1][0]*p[i][1]-p[i][0]*p[i-1][1] for i in range(len(p)))
            d.polygon([point(x,y) for x,y in p],fill=color if a>0 else (20,29,35))
    text(25,20,'V56 / Фигурная опора кармана и наклонная посадка слайдера',29)
    text(25,70,'Геометрические проекции и сечения CENTER. Не фотография и не симуляция печати.',21)
    o=v.load((v.EX/'clover_keychain_led_v56_center_parts.forma').read_text()).scene.objects
    point=lambda x,y:(400+x*25,630-y*22)
    draw(o['лист_верх'].manifold.project(),point,(65,85,98))
    def footprint(n):return o[n].manifold.translate([-26.39,-34,-4.2]).rotate([180,0,0]).project()
    for j in range(4):draw(footprint(f'отрывной_столбик_0_{j}_основание'),point,(97,190,144))
    draw(footprint('фигурный_столбик_0_основание'),point,(80,188,220))
    text(30,550,'Зелёный — обычные столбики; голубой — опора малого кармана.',19)
    text(840,170,'Дополнительный столбик повторяет',22)
    text(840,210,'форму малого кармана для ножки.',22)
    text(840,275,'Три отрывных контакта 0,4 × 0,4 мм.',21)
    text(840,315,'Общих крыш между опорами нет.',21)
    text(840,390,'Бортик юбки: +0,15 мм.',22)
    text(840,430,'LED: Ø5,10 → Ø5,00 мм (CENTER).',21)
    text(840,470,'Канавка: 1,00 → 0,90 мм.',21)
    for col,version in enumerate([55,56]):
        r=v.load((v.EX/f'clover_keychain_led_v{version}_center.forma').read_text()).scene.objects
        text(30+col*750,625,f'V{version}: сечение посадки X=0',23)
        point=lambda z,y:(375+col*750+(y-15.4)*65,925-(z+8.9)*90)
        window=v.m.CrossSection.square([3,9]).translate([-9.0,10.9])
        for n,color in [('крышка_клевера',(83,172,130)),('ползунок',(231,189,96))]:
            draw(r[n].manifold.rotate([0,90,0]).slice(0)^window,point,color)
    text(25,962,'Зелёный — крышка, жёлтый — слайдер. Наклон уменьшает нависание; качество мостов требует проверки.',19)
    path=ROOT/'docs/images/clover_led_v56_comparison.png';im.save(path);print(path)
if __name__=='__main__':main()
