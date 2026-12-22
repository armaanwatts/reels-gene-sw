"""Original portrait stationery. Generate once when indexing studio assets."""
import math
from pathlib import Path
from tempfile import NamedTemporaryFile
from PIL import Image, ImageDraw

PALETTES = {
    'butter': ('fff4ce','ef683e','265392'),
    'rose': ('ffe1ea','cb3461','5f4095'),
    'mint': ('dcf6e8','137763','ef8759'),
    'sky': ('dcedff','355bbd','ed6657'),
    'plum': ('281d3b','b799ff','fc926e'),
    'midnight': ('102840','54dfce','ffc864'),
}
DESIGNS = ('notebook','torn','orbit','checks','rays','waves','film','arch','graph','confetti')


def paper(design, palette):
    base, ink, accent = ['#'+v for v in palette]
    im = Image.new('RGB',(1080,1920),base)
    d = ImageDraw.Draw(im,'RGBA')
    faint = ink+'25'
    if design == 'notebook':
        for y in range(0,1920,70):
            d.line((0,y,1080,y),faint,2)
        d.line((88,0,88,1920),accent+'90',3)
        for y in range(60,1920,120):
            d.ellipse((18,y,46,y+28),ink+'75')
    elif design == 'torn':
        for edge, sign in [(0,1),(1920,-1)]:
            for depth,color in [(110,accent),(76,ink)]:
                points = [(x,edge+sign*(depth+32*math.sin(x/190)+12*math.sin(x*depth))) for x in range(0,1081,9)]
                d.polygon([(0,edge),*points,(1080,edge)],color)
    elif design == 'orbit':
        for x,y in [(0,0),(1080,1920)]:
            for radius in range(65,275,42):
                d.ellipse((x-radius,y-radius,x+radius,y+radius),outline=ink+'90',width=6)
            d.ellipse((x-130,y-130,x+130,y+130),accent)
    elif design == 'checks':
        for y in (0,60,1800,1860):
            for x in range(0,1080,60):
                d.rectangle((x,y,x+59,y+59),ink if (x+y)%120 else accent+'60')
    elif design == 'rays':
        for x in range(-3000,4200,400):
            d.polygon([(540,1450),(x,0),(x+190,0)],faint)
        d.ellipse((60,1450,1020,2410),accent+'70')
    elif design == 'waves':
        for y in (0,1660):
            for k in range(8):
                d.line([(x,y+25+k*14+20*math.sin(x/85+k*.34)) for x in range(0,1081,4)],ink if k%2 else accent,8)
    elif design == 'film':
        for x in (0,1014):
            d.rectangle((x,0,x+66,1920),ink)
            for y in range(12,1920,80):
                d.rounded_rectangle((x+12,y,x+54,y+52),7,base)
    elif design == 'arch':
        for k in range(6):
            pad=14+k*13
            d.rounded_rectangle((pad,pad,1080-pad,1920-pad),250-pad,outline=ink if k%2 else accent,width=7)
    elif design == 'graph':
        for x in range(0,1080,54):
            d.line((x,0,x,1920),faint,2)
            for y in range(0,1920,54):
                d.ellipse((x-3,y-3,x+3,y+3),ink+'88')
        for y in range(0,1920,54):
            d.line((0,y,1080,y),faint,2)
    elif design == 'confetti':
        for n in range(42):
            x,y = (n*313)%1080,(n*97)%110+1700*(n%2)
            d.regular_polygon((x,y,15+n%20),3+n%6,n*31,ink if n%3 else accent)
    return im


def ensure_papers(folder: Path):
    folder.mkdir(exist_ok=True,parents=True)
    for design in DESIGNS:
        for name, palette in PALETTES.items():
            path = folder/f'studio-{design}-{name}.png'
            if path.exists():
                continue
            with NamedTemporaryFile(dir=folder,delete=False) as tmp:
                temp = Path(tmp.name)
            try:
                paper(design,palette).save(temp,format='PNG',compress_level=2)
                temp.replace(path)
            finally:
                temp.unlink(missing_ok=True)
