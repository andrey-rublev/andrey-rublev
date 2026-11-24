"""Draw the six project covers. SVG is kept self-contained for GitHub image embeds.

Run manually after editing the card designs. Live GitHub metadata remains in
the native text index and can refresh independently of these illustrations.
"""
from base64 import b64encode
from functools import lru_cache
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
from lettering import HeroType

FONT = HeroType(HERE.parent / "v2" / "BricolageGrotesque.woff2")
PAPER, INK, BLUE, LIME = "#f4f1e5","#151c32","#263bb5","#d4ed6b"
COLORS = {
    'geo': ('#172b9c','#e7f0bb','#9ebaf8'), 'sap': ('#d9e9a0','#243d32','#819465'),
    'cadence': ('#edc2ad','#7a312b','#b77e6f'), 'vigil': ('#d7e3ec','#294f67','#8aa7b3'),
    'raize': ('#e2d2b2','#644b37','#a18a66'), 'portfolio': ('#161d35','#e7e6d6','#8691b6')
}
CARDS = {
    'geo': ('GeoGuessr AI','Computer vision',['Predicts a location from street-level pixels.','Right country on 82 of 100 guesses.'],'PyTorch  /  CLIP  /  Python'),
    'sap': ('SAP-AI','Reinforcement learning',['A Super Auto Pets agent and an','offline reinforcement learning lab.'],'Python  /  OCR  /  Gymnasium'),
    'cadence': ('Cadence','Behavioral authentication',['A sign-in prototype that learns from','typing rhythm and mouse clicks.'],'scikit-learn  /  FastAPI'),
    'vigil': ('Vigil','Community safety',['Maps incident reports and checks them','against accounts from nearby people.'],'Next.js  /  Mapbox  /  MongoDB'),
    'raize': ('Raize','Reconstruction planning',['Explores UNOSAT building-damage','assessments in navigable 3D.'],'Three.js  /  Gemini  /  Next.js'),
    'portfolio': ('nikhilkolli.com','Personal website',['My portfolio, dealt as a poker table.'],'TypeScript  /  React')
}


def line(points, stroke, width=1, fill="none", extra=""):
    pts = ' '.join(f'{x:.2f},{y:.2f}' for x,y in points)
    return f'<polyline points="{pts}" fill="{fill}" stroke="{stroke}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round" {extra}/>'


def txt(x,y,s,size,color=INK,weight=500,extra=""):
    return f'<text x="{x}" y="{y}" fill="{color}" font-family="system-ui,Arial,sans-serif" font-size="{size}" font-weight="{weight}" {extra}>{escape(s)}</text>'


def circle(x,y,r,c,edge="none",sw=1):
    return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{c}" stroke="{edge}" stroke-width="{sw}"/>'


@lru_cache(maxsize=None)
def image_uri(path):
    return "data:image/webp;base64," + b64encode(path.read_bytes()).decode("ascii")


NARROW_LEADS = {
    "geo": ["Geolocates street-view images.", "Right country on 82 of 100 guesses."],
    "sap": ["A Super Auto Pets agent with", "an offline reinforcement learning lab."],
    "cadence": ["Studies typing and click rhythms", "to help verify sign-ins."],
    "vigil": ["Checks local incident reports", "against accounts from nearby people."],
    "raize": ["Maps UNOSAT building damage", "in explorable 3D."],
    "portfolio": ["My portfolio as a poker table."],
}


def artwork(key, x, y, width, height):
    base = COLORS[key][0]
    out = [f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="{base}"/>']
    if key == "portfolio":
        source = image_uri(HERE.parent/"v2"/"hero-deck.webp")
        size = min(width*.88,height*1.20)
        cx,cy=x+width*.55,y+height*.54
        out += [f'<ellipse cx="{cx:.1f}" cy="{cy+height*.15:.1f}" rx="{width*.42:.1f}" ry="{height*.40:.1f}" fill="none" stroke="#7382a3" stroke-width="1" opacity=".45"/>',
                f'<image x="{cx-size/2:.1f}" y="{cy-size/2:.1f}" width="{size:.1f}" height="{size:.1f}" href="{source}"/>']
    else:
        source = image_uri(HERE/"plates"/f"{key}.webp")
        iw,ih=(900,510) if key=="geo" else (768,512)
        scale=max(width/iw,height/ih)
        ix=x+(width-iw*scale)/2
        # Keep keycaps and the scale model inside even the shallow banner.
        center={"sap":.46,"cadence":.53,"vigil":.48,"raize":.51,"geo":.49}[key]
        iy=y+height/2-ih*scale*center
        iy=min(y,max(y+height-ih*scale,iy))
        out.append(f'<image x="{ix:.2f}" y="{iy:.2f}" width="{iw*scale:.2f}" height="{ih*scale:.2f}" href="{source}"/>')
    return '<g clip-path="url(#art)">' + ''.join(out) + '</g>'


def svg_card(key, variant):
    name,category,lines,stack=CARDS[key]
    if variant=="feature":
        w,h=846,223
        art=(438,0,408,h)
        x,title_y,title_size,copy_y,copy_size=27,94,49,130,17
    elif variant=="medium":
        w,h=570,172
        art=(0,0,192,h)
        x,title_y,title_size,copy_y,copy_size=211,70,35,102,15.5
    elif variant=="narrow":
        w,h=288,233
        art=(0,0,w,111)
        x,title_y,title_size,copy_y,copy_size=14,148,30,171,14.7
        lines=NARROW_LEADS[key]
    else:
        w,h=420,258
        art=(0,0,w,135)
        x,title_y,title_size,copy_y,copy_size=19,175,34,200,16
    ax,ay,aw,ah=art
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img"><title>{escape(name)} — {escape(category)}</title>',
         f'<defs><clipPath id="body"><rect width="{w}" height="{h}" rx="8"/></clipPath><clipPath id="art"><rect x="{ax}" y="{ay}" width="{aw}" height="{ah}"/></clipPath></defs><g clip-path="url(#body)">',
         f'<rect width="{w}" height="{h}" fill="{PAPER}"/>',artwork(key,*art)]
    if variant in ("feature","medium"):
        out.append(txt(x,34 if variant=="feature" else 26,category,15 if variant=="feature" else 12.5,BLUE,650))
    out.append(FONT.outline(name,x-1,title_y,title_size if key!="portfolio" else title_size*.91,INK,display=True,spacing=-1.))
    for i,wording in enumerate(lines):
        out.append(txt(x,copy_y+i*(22 if variant=="feature" else 19),wording,copy_size,INK))
    if variant=="feature":
        out.append(line([(x,179),(409,179)],"#c9c9ba",1))
    out.append(txt(x,h-15,stack,13.5 if variant in ("feature","regular") else 12.5,"#414a50",600))
    arrow_x,arrow_y=w-21,21
    out.extend((circle(arrow_x,arrow_y,12,PAPER),line([(arrow_x-4,arrow_y+4),(arrow_x+4,arrow_y-4),(arrow_x-3,arrow_y-4)],INK,1.6),
                line([(arrow_x+4,arrow_y-4),(arrow_x+4,arrow_y+3)],INK,1.6),'</g>',
                f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="8" fill="none" stroke="#899082" stroke-opacity=".52"/></svg>'))
    return ''.join(out)


def toolkit(narrow):
    w,h=(318,194) if narrow else (846,110)
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}"><rect width="{w}" height="{h}" rx="8" fill="#e7eadb"/>']
    cols=[("Languages",["Python · TypeScript · Java"]),("Models & agents",["PyTorch · PennyLane · MCP"]),("Apps & infrastructure",["React · Next.js · FastAPI","Three.js · Flutter · AWS"])]
    for i,(head,tools) in enumerate(cols):
        x,y=(17,23+i*56) if narrow else (20+i*275,29)
        if not narrow and i: out.append(line([(x-14,18),(x-14,h-18)],'#b5bea9'))
        out.append(txt(x,y,head,14,'#3b5143',680))
        for j,s in enumerate(tools): out.append(txt(x,y+25+j*20,s,16 if narrow else 17,INK,550))
    return ''.join([*out,'</svg>'])


if __name__=="__main__":
    for key in CARDS:
        variants=["narrow","medium","feature"] if key in ("geo","portfolio") else ["narrow","medium","regular"]
        for v in variants:
            (HERE/f"{key}-{v}.svg").write_text(svg_card(key,v),encoding="utf-8")
    for narrow in (False,True):
        (HERE/("tools-mobile.svg" if narrow else "tools.svg")).write_text(toolkit(narrow),encoding="utf-8")
