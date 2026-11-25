"""Render the continuous poker cover and its optional close-up.

Use Python with Pillow, NumPy, FontTools, Brotli and FFmpeg (libaom-av1), then run
python assets/v5/build_loop.py --layout wide mid mobile film
The legacy render module provides perspective texturing and a true depth buffer.
"""
import argparse
from dataclasses import dataclass
import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
from stock_prints import build_faces
from engraving import engraved_back
from lettering import Typography
from render_cards import Textures, UV_HEIGHT, UV_WIDTH, render

from packet_cut import CUT_PERIOD, OPENING, PERIOD, playback_time, SPRING_START, SPRING_TIME, smooth, beat, deck, optics
FPS = 30
TAU = 2 * math.pi
FORMATS = {
    # canvas, stage origin, projected card height, horizontal image crop
    "wide": ((846, 328), (592, 170), 151, 312),
    "mid": ((560, 255), (390, 136), 107, 175),
    "mobile": ((360, 342), (180, 225), 106, 0),
    "film": ((740, 482), (374, 243), 217, 0),
}


def print_faces():
    """Recover the photographed front face using four points inside its stock edge."""
    textures = Textures(HERE / "faces")
    photo = Image.open(HERE.parent / "v2" / "hero-deck.webp").convert("RGB")
    size = (UV_WIDTH, UV_HEIGHT)
    original_ace = photo.transform(size, Image.Transform.QUAD,
        (351, 75, 167, 557, 517, 644, 650, 146), Image.Resampling.BICUBIC)
    mask = textures.faces["ace-spades"].getchannel("A")
    original_ace.putalpha(mask)
    textures.faces["first-ace"] = original_ace
    y, x = np.mgrid[:UV_HEIGHT, :UV_WIDTH]
    grain = np.random.default_rng(24).normal(0, 3.5, (UV_HEIGHT, UV_WIDTH))
    for name in ("blue-foil", "dot-field"):
        glow = np.exp(-1.7*((x/420-.18)**2+(y/600-.15)**2))
        pixels = np.array([11,25,95]) + glow[:, :, None] * [16,36,92] + grain[:, :, None]
        field = Image.fromarray(np.uint8(pixels.clip(0,255))).convert("RGBA")
        draw = ImageDraw.Draw(field)
        if name == "blue-foil":
            for i in range(31):
                r = 13 + i * 8
                cy = 280 + 32 * math.sin(i * .12)
                points = [(210 + (r * (.85 + .11*math.sin(3*a+i*.04))) * math.cos(a),
                           cy + (r * (1.18 + .12*math.cos(2*a))) * math.sin(a))
                          for a in np.linspace(0, TAU, 140)]
                draw.line(points, fill=(69,95,183), width=2)
        else:
            for xx in range(10,420,12):
                for yy in range(14,600,12):
                    ridge = 330 - xx*.43 + 58*math.sin(xx/81)
                    r = 2.8*math.exp(-((yy-ridge)/103)**2)
                    if r > .65:
                        draw.ellipse((xx-r,yy-r,xx+r,yy+r),fill=(223,228,233))
            draw.ellipse((264,178,281,195), fill=(200,230,63))
        draw.rounded_rectangle((3,3,416,596), radius=23, outline=(92,115,190), width=2)
        field.putalpha(mask)
        textures.faces[name] = field
    textures.faces["back"] = engraved_back(size, mask)
    build_faces(textures, Typography(), mask)
    return textures


def background(layout, typography, scale):
    (w,h), origin, _, _ = FORMATS[layout]
    width, height = round(w*scale),round(h*scale)
    y,x = np.ogrid[:height,:width]
    xx, yy = x/scale, y/scale
    light = np.exp(-2.8*((xx/w-.60)**2+(yy/h-.28)**2))
    vignette = np.clip((xx/w-.45)**2+(yy/h-.5)**2, 0,1)
    rgb = np.array((231,229,216)) + light[:,:,None]*[16,15,15] - vignette[:,:,None]*[5,5,7]
    canvas = Image.fromarray(np.uint8(rgb)).convert("RGB")
    if layout == "film":
        return canvas
    d = ImageDraw.Draw(canvas)
    mobile = layout == "mobile"
    margin = {"wide":32,"mid":22,"mobile":18}[layout]
    size = {"wide":88,"mid":63,"mobile":52}[layout]
    ink, primary = "#171e37","#17299b"
    def text_at(x,y,txt,sz,style,fill):
        d.text((round(x*scale),round(y*scale)),txt,fill=fill,
               font=typography.font(style,sz*scale),anchor="ls")
    if mobile:
        text_at(margin,29,"Computer Engineering at Purdue",13,"accent",ink)
        text_at(margin-2,86,"Nikhil Kolli",size,"display",primary)
    else:
        text_at(margin,37 if layout=="wide" else 31,"Computer Engineering at Purdue",15 if layout=="wide" else 12.5,"accent",ink)
        y1 = 135 if layout=="wide" else 101
        text_at(margin-3,y1,"Nikhil",size,"display",primary)
        text_at(margin-3,y1+size*.85,"Kolli",size,"display",primary)
        text_at(margin,h-27,"Machine learning  /  Software",15 if layout=="wide" else 12.5,"normal",ink)
    return canvas


@dataclass(frozen=True)
class TrackingCamera:
    size: tuple
    origin: tuple
    scale: float
    basis: np.ndarray
    focus: np.ndarray
    distance: float = 7.5

    @property
    def eye(self):
        return self.focus + self.distance*self.basis[2]

    def project(self, vertices):
        view = (vertices-self.focus) @ self.basis.T
        depth = 1./(self.distance-view[:,2])
        xy = view[:,:2] * (depth*self.distance*self.scale)[:,None] + self.origin
        return xy, depth


def project_stage(layout, t, density=1., top=None):
    size, origin, card_height, left = FORMATS[layout]
    if top is None:
        _, top = deck(t)
    basis, cut, ribbon, turn, fold, cut_time = optics(t)
    zoom = (1.22 if layout in ("wide","film") else 1.12) - .29*cut - .20*ribbon - .10*turn
    lead = {"wide":11, "mid":8, "mobile":1, "film":2}[layout]
    wheel = beat(cut_time / CUT_PERIOD,.655,.862,.995)
    zoom -= .27*wheel
    zoom = zoom*(1-fold) + (.713 if layout in ("wide","film") else .698)*fold
    follow_x = .25*card_height*ribbon*(1-fold) - .135*card_height*fold
    follow_y = card_height*.14*beat(cut_time / CUT_PERIOD,.58,.70,.80)*(1-fold) + .038*card_height*fold - .27*card_height*wheel
    center = ((origin[0]-left-lead-follow_x)*density, (origin[1]-5+follow_y)*density)
    focus = np.array((0.,0.,(top-.21)*.52))
    time=t%PERIOD
    source_track=1-smooth((time-SPRING_START)/.72)
    catch_track=smooth((time-(SPRING_START+SPRING_TIME-.65))/.65)
    end_weight=fold*(source_track+catch_track)
    zoom+=.28*end_weight
    focus[0]+=.61*fold*(catch_track-source_track)
    focus[1]+=.095*fold*(catch_track-source_track)
    stage_size = (round(size[0]*density)-round(left*density),round(size[1]*density))
    return TrackingCamera(stage_size,center,card_height*density*zoom,basis,focus)


def create_shot(layout, density):
    output_density = density
    density *= 1.52
    size, origin, card_height, left = FORMATS[layout]
    textures = print_faces()
    plate = background(layout, Typography(), density)
    box = (round(left*density),0,*plate.size)
    stage = plate.crop(box)
    def shot(t):
        t = playback_time(t)
        cards, top = deck(t)
        screen = project_stage(layout,t,density,top)
        result = render(stage,screen,cards,textures,(79,75,75))
        image = plate.copy()
        image.paste(result,box[:2])
        return image.resize(tuple(round(x*output_density) for x in size), Image.Resampling.LANCZOS)
    return shot


def write_avif(frames, fps, target):
    """Give supporting browsers motion-compensated frames; WebP is the fallback."""
    w,h=frames[0].size
    temporary=target.with_suffix(".avif.tmp")
    command=["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24",
             "-s",f"{w}x{h}","-framerate",str(fps),"-i","pipe:0","-an",
             "-c:v","libaom-av1","-cpu-used","7","-threads","4","-row-mt","1",
             "-crf","29","-b:v","0","-g",str(4*fps),"-pix_fmt","yuv420p","-loop","0","-f","avif",str(temporary)]
    try:
        with subprocess.Popen(command,stdin=subprocess.PIPE) as encoder:
            for frame in frames:
                encoder.stdin.write(frame.tobytes())
            encoder.stdin.close()
            if encoder.wait():
                raise RuntimeError(f"AVIF encoding failed for {target.name}")
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layout", nargs="+", choices=FORMATS, default=list(FORMATS))
    parser.add_argument("--output", type=Path, default=HERE)
    parser.add_argument("--proof", action="store_true")
    parser.add_argument("--fps", type=int, default=FPS)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    for layout in args.layout:
        shot = create_shot(layout, 1.)
        if args.proof:
            for i in (0, 2, 3.1, 4.7, 5.3, 7.3, 8.7, 10.8):
                shot(i).save(args.output/f"{layout}-{i:.1f}.png")
            continue
        frame_count=round(args.fps*PERIOD)
        frames=[shot(PERIOD*i/frame_count) for i in range(frame_count)]
        milliseconds=[round(PERIOD*1000*i/frame_count) for i in range(frame_count+1)]
        durations=[b-a for a,b in zip(milliseconds,milliseconds[1:])]
        end = args.output/f"{layout}.webp"
        temp = end.with_suffix(".tmp")
        frames[0].save(temp,format="WEBP",save_all=True,append_images=frames[1:],loop=0,
                       duration=durations,quality=71,method=5,kmin=9,kmax=16)
        temp.replace(end)
        shot(-OPENING).save(args.output/f"{layout}-still.webp",quality=91,method=6)
        write_avif(frames,args.fps,end.with_suffix(".avif"))
        print(end.name,end.stat().st_size,end.with_suffix(".avif").stat().st_size,flush=True)


if __name__ == "__main__":
    main()
