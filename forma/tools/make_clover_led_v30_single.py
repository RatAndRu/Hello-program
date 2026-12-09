#!/usr/bin/env python3
"""V30: V28 single seam profile with V29 flush diamond and mechanics."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
import make_clover_led_v29_split as v29
import make_clover_led_v28_contours as v28
from make_clover_led_v26_flat_y import line
from make_clover_led_v22_standalone import standalone
EX=ROOT/'examples'
outline=v29.outline
seam_section=v28.seam_section


def build_reference(side):
    text=v29.build_reference(side)
    args=v29.geom.profile_args(seam_section())
    for i in range(1,5):
        text=line(text,f'межлист_лицо_{i}_проф',f'межлист_лицо_{i}_проф = extrude {args} height=0.50')
        text=line(text,f'межлист_бок_{i}_проф',f'межлист_бок_{i}_проф = extrude {args} height=12.20')
    text='\n'.join(l for l in text.splitlines() if not l.startswith('#'))
    return '''# V30: одиночные плавные разделители V28, утопленный ромб и механика V29.
# Раздвоение удалено на лице, боковинах и кромке крышки.
# CENTER: соединение с LED-кольцом без перемычки; SIDE: LED на торце, соединения нет.
# Корпус 12 / 11.8 мм; пружины, их позиции, посадки и слайдер сохранены из V29.
# Ромб без внешнего выступа, с внутренним дном. Печать и прочность не испытаны.
'''+text.rstrip()+'\n'


def main():
    for tag in ['center','side']:
        text=build_reference(tag=='side')
        (EX/f'clover_keychain_led_v30_{tag}_reference.forma').write_text(text)
        (EX/f'clover_keychain_led_v30_{tag}.forma').write_text(standalone(text).replace('АВТОНОМНАЯ V22','АВТОНОМНАЯ V30'))

if __name__=='__main__':main()
