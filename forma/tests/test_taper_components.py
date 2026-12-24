"""Backward-compatible taper and smooth single-component narrowing."""
from pathlib import Path
import sys
import pytest
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
from make_clover_v72_mini import load

def solid(extra):
    return load('a = box size=[8,12,4] at=[0,0,0]\nb = taper [a] '+extra+'\n').scene.objects['b'].manifold

def test_default_taper_keeps_legacy_frustum():
    a=solid('axis=y factor=.5 refine=0')
    # Along Y the orthogonal X/Z sections shrink linearly: volume integral of f².
    assert a.volume()==pytest.approx(8*12*4*(1+.5+.25)/3)
    assert a.bounding_box()[2]==pytest.approx(0.)

def test_only_x_changes_not_y_or_z():
    a=solid('axis=y components=x start_factor=.9 factor=.7 range=[-3,3] smooth=true')
    b=a.bounding_box()
    assert b[1]==pytest.approx(-6.) and b[4]==pytest.approx(6.)
    assert b[2]==pytest.approx(0.) and b[5]==pytest.approx(4.)
    for y in [-5.,-3.,-1.5,0.,1.5,3.,5.]:
        t=max(0.,min(1.,(y+3)/6));s=.9-.2*t*t*(3-2*t)
        # Rotate Y onto Z to measure the actual cross section.
        box=a.rotate([90,0,0]).slice(y).bounds()
        assert box[2]-box[0]==pytest.approx(8*s,abs=.015)
        assert box[3]-box[1]==pytest.approx(4.,abs=1e-5)

@pytest.mark.parametrize('extra',['axis=y components=y','axis=y range=[1,1]','axis=y range=[3,-3]'])
def test_invalid_profile_rejected(extra):
    with pytest.raises(RuntimeError,match="taper:"):solid(extra)


def test_explicit_edge_resolution_keeps_curve_accurate():
    a=solid('axis=y components=x start_factor=.9 factor=.7 range=[-3,3] smooth=true max_edge=.25')
    for y in [-2.,-1.,1.,2.]:
        t=(y+3)/6;s=.9-.2*t*t*(3-2*t)
        b=a.rotate([90,0,0]).slice(y).bounds()
        assert b[2]-b[0]==pytest.approx(8*s,abs=.002)


@pytest.mark.parametrize('operation',['twist [a] angle=30 axis=y','bend [a] angle=30'])
def test_other_warp_operations_keep_working(operation):
    result=load('a = box size=[8,12,4]\nb = '+operation+'\n')
    assert result.scene.objects['b'].manifold.volume()>0
