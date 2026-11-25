"""Rank the complete deck for the spring, using the two blue inks and ivory stock."""
import math
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from pack_order import CARDS

PIPS={
    'A':[(0,0)],'2':[(0,-1),(0,1)],'3':[(0,-1),(0,0),(0,1)],
    '4':[(-1,-1),(1,-1),(-1,1),(1,1)],
    '5':[(-1,-1),(1,-1),(0,0),(-1,1),(1,1)],
    '6':[(x,y) for x in (-1,1) for y in (-1,0,1)],
    '7':[(x,y) for x in (-1,1) for y in (-1,0,1)]+[(0,-.5)],
    '8':[(x,y) for x in (-1,1) for y in (-1,0,1)]+[(0,-.5),(0,.5)],
    '9':[(x,y) for x in (-1,1) for y in (-1,-.33,.33,1)]+[(0,0)],
    '10':[(x,y) for x in (-1,1) for y in (-1,-.33,.33,1)]+[(0,-.70),(0,.70)],
}


def pip(suit, color, size):
    base=Image.new('RGBA',(88,88))
    d=ImageDraw.Draw(base)
    if suit=='diamonds':
        d.polygon(((44,1),(79,44),(44,87),(9,44)),fill=color)
    elif suit=='clubs':
        for x,y in ((44,23),(23,48),(65,48)):
            d.ellipse((x-20,y-20,x+20,y+20),fill=color)
        d.polygon(((44,38),(34,77),(27,86),(60,86),(53,77)), fill=color)
    else:
        a=np.linspace(0,2*math.pi,144)
        x=44+2.5*16*np.sin(a)**3
        y=39-2.53*(13*np.cos(a)-5*np.cos(2*a)-2*np.cos(3*a)-np.cos(4*a))
        if suit=='spades':
            y=78-y*.87
            d.polygon(((44,43),(38,72),(29,86),(59,86),(51,72)),fill=color)
        d.polygon(list(zip(x,y)),fill=color)
    return base.resize((size,size),Image.Resampling.LANCZOS)


def build_faces(textures, typography,mask):
    textures.faces['king-hearts']=Image.open(Path(__file__).resolve().parent/'plates/king-hearts.png').convert('RGBA')
    textures.faces['king-hearts'].putalpha(mask)
    w,h=mask.size
    noise=np.random.default_rng(52).normal(0,1.7,(h,w,1))
    stock=Image.fromarray(np.uint8(np.clip(np.array((240,232,213))+noise,0,255))).convert('RGBA')
    for i,(rank,suit,name) in enumerate(CARDS):
        if name in textures.faces:continue
        ivory=i%6 in (2,4) and rank in PIPS and i not in (15,47,49)
        color=('#a43839' if suit in ('hearts','diamonds') else '#233358') if ivory else '#c9d1e4'
        field=stock.copy() if ivory else textures.faces['dot-field' if i%3==0 or i in (15,49) else 'blue-foil'].copy()
        if ivory:
            mark=pip(suit,color,114 if rank=='A' else 50)
            for px,py in PIPS[rank]:
                glyph=mark.transpose(Image.Transpose.ROTATE_180) if py>0 else mark
                field.alpha_composite(glyph,(round(w/2+83*px-mark.width/2),round(h/2+159*py-mark.height/2)))
        index=Image.new('RGBA',(68,109));d=ImageDraw.Draw(index)
        d.text((32,44),rank,anchor='ms',font=typography.font('accent',38),fill=color)
        index.alpha_composite(pip(suit,color,24),(20,50))
        field.alpha_composite(index,(5,12))
        field.alpha_composite(index.transpose(Image.Transpose.ROTATE_180),(w-73,h-121))
        field.putalpha(mask);textures.faces[name]=field
