import math
BARS=["#e8d21d","#22c7d6","#35c759","#d63fd0","#f0413a"]
def svg():
    # C ring centre (232,256); gap faces right; five rising test-card bars = the "5"
    cx,cy=(246,256); r=162; w=58
    a=math.radians(47)
    x=cx+r*math.cos(a); y1=cy-r*math.sin(a); y2=cy+r*math.sin(a)
    out=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">\n<title>C5CAST</title>\n<rect x="8" y="8" width="496" height="496" rx="104" fill="#14201c"/>\n<rect x="14" y="14" width="484" height="484" rx="98" fill="none" stroke="#2f7f5c" stroke-width="12"/>\n'
    out+=f'<path d="M{x:.1f} {y1:.1f}A{r} {r} 0 1 0 {x:.1f} {y2:.1f}" fill="none" stroke="#fff" stroke-width="{w}" stroke-linecap="butt"/>\n'
    bw,gap,x0=(44,10,196); base=326
    for i,c in enumerate(BARS):
        h=48+i*26
        out+=f'<rect x="{x0+i*(bw+gap)}" y="{base-h}" width="{bw}" height="{h}" rx="6" fill="{c}"/>\n'
    return out+'</svg>\n'
open('c5cast.svg','w').write(svg())
# 16 and 24 px version: drawn on a 16-pixel grid with three bars, because five would blur together
def small():
    cx,cy,r=7.5,8,5; a=math.radians(50); x=cx+r*math.cos(a); d=r*math.sin(a)
    o='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" width="512" height="512">\n<rect width="16" height="16" rx="3" fill="#14201c"/>\n'
    o+=f'<path d="M{x:.2f} {cy-d:.2f}A{r} {r} 0 1 0 {x:.2f} {cy+d:.2f}" fill="none" stroke="#fff" stroke-width="2"/>\n'
    for bx,h,c in((6,2,BARS[0]),(9,4,BARS[2]),(12,6,BARS[4])): o+=f'<rect x="{bx}" y="{10-h}" width="2" height="{h}" fill="{c}"/>\n'
    return o+'</svg>\n'
open('c5cast-small.svg','w').write(small())
