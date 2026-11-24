"""Render an editorial globe from Natural Earth's public-domain 1:110m land data.

Source: naturalearthdata.com/downloads/110m-physical-vectors/110m-land/
The pins illustrate the geography project. Its measured results are in the evaluation map.
"""
from pathlib import Path
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

DIR=Path(__file__).resolve().parent/'plates'


def land_mask():
    w,h=2880,1440
    mask=Image.new('L',(w,h))
    pen=ImageDraw.Draw(mask)
    geo=json.loads((DIR/'ne_110m_land.geojson').read_text(encoding='utf8'))
    for feature in geo['features']:
        g=feature['geometry']
        polygons=g['coordinates'] if g['type']=='MultiPolygon' else [g['coordinates']]
        for polygon in polygons:
            for i,ring in enumerate(polygon):
                pen.polygon([((lon+180)*w/360,(90-lat)*h/180) for lon,lat in ring],fill=0 if i else 255)
    return np.asarray(mask.filter(ImageFilter.GaussianBlur(.75)))/255


def main():
    land=land_mask()
    w,h=900,510
    yy,xx=np.mgrid[:h,:w]
    cx,cy,r=468,240,233
    x,y=(xx-cx)/r, -(yy-cy)/r
    z=np.sqrt(np.maximum(0,1-x*x-y*y))
    elevation=np.radians(20); longitude=np.radians(-26)
    lat=np.arcsin(np.clip(y*np.cos(elevation)+z*np.sin(elevation),-1,1))
    lon=longitude+np.arctan2(x,z*np.cos(elevation)-y*np.sin(elevation))
    uvx=((lon/(2*np.pi)+.5)*land.shape[1]).astype(int)%land.shape[1]
    uvy=np.clip(((.5-lat/np.pi)*land.shape[0]).astype(int),0,land.shape[0]-1)
    surface=land[uvy,uvx]
    intensity=np.clip(-.49*x+.60*y+.67*z,0,1)
    rng=np.random.default_rng(124)
    tooth=rng.normal(0,2.0,(h,w))
    ocean=np.array((34,53,133))+(intensity[:,:,None])*[37,55,116]
    mass=np.array((173,161,134))+(intensity[:,:,None])*[76,77,70]
    rgb=ocean*(1-surface[:,:,None])+mass*surface[:,:,None]
    # The fine coordinate lattice is printed on the material and curves over the limb.
    mlon=np.abs(np.sin(lon*12)); mlat=np.abs(np.sin(lat*12))
    ink=np.exp(-np.minimum(mlon,mlat)**2/.00038)*.24
    rgb=rgb*(1-ink[:,:,None])+np.array((214,218,238))*ink[:,:,None]
    relief=surface-np.roll(surface,2,axis=0)
    rgb=rgb*(.83+.17*z)[:,:,None]+(tooth+relief*16)[:,:,None]
    rim=(1-z)**7
    rgb+=rim[:,:,None]*np.array((11,14,25))
    mask=np.clip((1-np.sqrt(x*x+y*y))*r+.5,0,1)
    lighting=np.exp(-((xx-245)/600)**2-((yy-80)/490)**2)
    shadow=np.exp(-((xx-cx-52)/218)**2-((yy-453)/27)**2)
    table=np.array((16,27,86))+lighting[:,:,None]*[15,30,96]-shadow[:,:,None]*[14,20,41]+tooth[:,:,None]*.68
    image=Image.fromarray(np.uint8(np.clip(rgb*mask[:,:,None]+table*(1-mask[:,:,None]),0,255)))
    # Inlaid print marks, lit from the same upper left as the stock.
    pen=ImageDraw.Draw(image)
    for lo,la in [(-73,41),(-43,-21),(-.5,51),(4,6)]:
        d=np.radians(lo)-longitude; la=np.radians(la)
        vx=np.cos(la)*np.sin(d)
        vy=np.sin(la)*np.cos(elevation)-np.cos(la)*np.cos(d)*np.sin(elevation)
        px,py=cx+r*vx,cy-r*vy
        pen.ellipse((px-6,py-6,px+6,py+6),fill='#192a60')
        pen.ellipse((px-4,py-5,px+4,py+3),fill='#d9ed82')
    image.save(DIR/'geo.webp',quality=86,method=6)


if __name__=='__main__':
    main()
