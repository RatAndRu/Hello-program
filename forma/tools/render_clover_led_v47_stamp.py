"""2D drawing from the actual stamp contour and circular ring dimensions."""
from pathlib import Path
import json,re,sys
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v47_thin_stamp_ring as g

def main():
    source=(g.EX/'clover_keychain_led_v47_center.forma').read_text()
    pts=json.loads(re.search(r'^клеймо_профиль = extrude profile=(\[.*?\]) height',source,re.M)[1])
    scale=2;im=Image.new('RGB',(1600*scale,1000*scale),(21,30,35));d=ImageDraw.Draw(im)
    font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n*scale)
    d.text((30*scale,20*scale),'V47 / тонкая рамка отдельно от клевера',font=font(30),fill='white')
    d.text((30*scale,65*scale),'Проекция реальной геометрии гравировки; не фотография печати.',font=font(20),fill=(176,196,203))
    for col,(title,inner,outer) in enumerate([('V46 / было',7.85,8.30),('V47 / стало',g.INNER_R,g.OUTER_R)]):
        cx=(400+col*800)*scale;cy=490*scale;s=33*scale
        d.text(((35+col*800)*scale,120*scale),title,font=font(25),fill='white')
        d.polygon([(cx+x*s,cy-y*s) for x,y in pts],fill=(82,188,203))
        d.ellipse((cx-outer*s,cy-outer*s,cx+outer*s,cy+outer*s),outline=(244,183,95),width=round((outer-inner)*s))
        # Draw both true boundary circles with the annulus confined to the correct radii.
        for radius in [inner,outer]:
            d.ellipse((cx-radius*s,cy-radius*s,cx+radius*s,cy+radius*s),outline=(244,183,95),width=1)
        text='Ширина 0.45 мм / Ø16.60 мм' if col==0 else 'Ширина 0.30 мм / Ø18.20 мм'
        d.text(((35+col*800)*scale,840*scale),text,font=font(23),fill='white')
        text='Рамка пересекалась с контуром.' if col==0 else 'Зазор до всего клевера ≥0.61 мм.'
        d.text(((35+col*800)*scale,885*scale),text,font=font(21),fill=(176,196,203))
    out=ROOT/'docs/images/clover_led_v47_stamp.png';im.resize((1600,1000),Image.Resampling.LANCZOS).save(out);print(out)
if __name__=='__main__':main()
