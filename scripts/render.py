"""Frame-accurate diagrams: node state is reconstructed locally for each shot."""
import functools
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W,H,FPS=1920,1080,24
INK='#193640'
PAPER='#fff9ed'
LIGHT='#f4e6cc'
HOT='#ce4629'
GOLD='#ffbb49'
PALETTE={'N':'#087966','C':'#225c9b','M':'#166591','H':'#af4132','D':'#aa4428'}
FONT=os.environ.get('EXPLAIN_FONT','/System/Library/Fonts/Hiragino Sans GB.ttc')


@functools.lru_cache(128)
def font(size):
    return ImageFont.truetype(FONT,size,index=2 if FONT.endswith('Hiragino Sans GB.ttc') else 0)


def label(d,x,y,text,size,width,color=INK):
    if not text:
        return
    f=font(size)
    if f.getlength(text)>width:
        size=int(size*width/f.getlength(text))
        if size<26:
            raise ValueError('文字过长，请拆分：'+text)
        f=font(size)
    d.text((x,y),text,font=f,fill=color,anchor='mm')


def ease(v):
    u=max(0,min(1,v))
    return u*u*(3-2*u)


def reading_order(targets, positions):
    remaining=sorted(targets,key=lambda key:positions[key][1])
    while remaining:
        # Anchor to the first baseline, so small offsets cannot chain across rows.
        bottom=positions[remaining[0]][1]+20
        end=next((i for i,k in enumerate(remaining) if positions[k][1]>bottom),len(remaining))
        yield from sorted(remaining[:end],key=lambda key:positions[key][0])
        remaining=remaining[end:]


def pen_schedule(scene):
    """Share each overlapping drawing window without moving later narration."""
    positions={n['id']:(n['x'],n['y']) for n in scene['nodes']}
    batch=[]
    end=0
    for event in scene['events']:
        at=event['at']
        action=event['action']
        if batch and (at>=end or action=='隐藏'):
            yield from pen_slots(batch,positions,start,min(end,at))
            batch=[]
        if action=='画出':
            if not batch:
                start=end=at
            batch.extend(event['targets'])
            end=max(end,at+event['seconds'])
        elif action=='移动' and 'target' in event:
            # A hidden node may be drawn again at its new position.
            if event['target'] not in batch:
                positions[event['target']]=(event['x'],event['y'])
    if batch:
        yield from pen_slots(batch,positions,start,end)


def pen_slots(batch,positions,start,end):
    last=start
    for i,key in enumerate(reading_order(batch,positions),1):
        until=end if i==len(batch) else start+(end-start)*i/len(batch)
        yield key,last,until
        last=until


def state(scene,t):
    objects={n['id']:dict(n,visible=False,glow=0) for n in scene['nodes']}
    paths=[]
    # A new reveal after a hide is a new lifetime of the same node.
    starts={}
    for key,start,end in pen_schedule(scene):
        if start>t:
            break
        starts[key]=start
        p=1 if t>=end else (t-start)/(end-start)
        objects[key].update(visible=True,reveal=p)
    for e in scene['events']:
        if t<e['at']:
            break
        kind=e['action']
        elapsed=t-e['at']
        p=min(1,elapsed/e.get('seconds',1))
        if kind=='画出':
            continue
        if kind=='移动' and 'from' in e:
            if p<1:
                paths.append((e,p))
        elif kind!='停顿':
            obj=objects[e['target']]
            if kind=='改值':
                obj['value']=e['value']
            elif kind=='隐藏' and starts.get(e['target'],-1)<e['at']:
                obj['visible']=False
            elif kind=='移动':
                for a in ['x','y']:
                    obj[a]+=(e[a]-obj[a])*ease(p)
            elif kind=='高亮' and p<1:
                obj['glow']=1+math.sin(5*math.pi*p)*.12
    return objects,paths


@functools.lru_cache(192)
def tile(kind,name,value,accent):
    size={'computer':(420,370),'server':(420,370),'box':(370,200),'bit':(180,210),
          'glyph':(260,280),'block':(80,80),'text':(min(1300,max(100,math.ceil(font(56).getlength(value or name))+28)),90)}[kind]
    a=Image.new('RGBA',size)
    w,h=size
    d=ImageDraw.Draw(a)
    def rect(coords,c=PAPER,r=14,stroke=5):
        d.rounded_rectangle(coords,r,c,INK,stroke)
    if kind in ('computer','server'):
        d.ellipse((42,225,378,251),LIGHT)
        if kind=='computer':
            rect((179,160,241,222),'#afcad0')
            rect((124,213,296,231),'#cde6df',6)
            rect((38,9,382,194),'#bcd5db',21,7)
            rect((53,24,367,158),PAPER,9,4)
            for x,col in [(74,HOT),(94,GOLD),(114,accent)]:
                d.ellipse((x,38,x+11,49),col)
            d.line((56,60,363,60),INK,3)
            d.ellipse((169,72,248,148),'#b4e2d6',INK,4)
            d.ellipse((191,72,226,148),outline=INK,width=3)
            d.line((170,110,246,110),INK,3)
            d.line((182,175,238,175),INK,5)
        else:
            for y in (7,79,151):
                rect((72,y+11,348,y+83),'#7ba6aa')
                rect((72,y,348,y+69),'#d0e5df',14,6)
                for x in (100,116,132):
                    d.line((x,y+20,x,y+48),INK,6)
                for x,col in [(274,accent),(310,GOLD)]:
                    d.ellipse((x-11,y+22,x+11,y+44),col,INK,3)
        label(d,210,279,name,48,410)
        label(d,210,341,value,38,414,accent)
    elif kind=='box':
        rect((12,14,366,196),LIGHT)
        rect((3,3,355,184))
        label(d,179,62 if value else 92,name,46,328)
        label(d,179,133,value,38,326,accent)
    elif kind=='bit':
        rect((19,7,161,145),GOLD if value=='1' else '#e1e7e4',26)
        label(d,90,76,value,84,128)
        label(d,90,179,name,37,175,accent)
    elif kind=='block':
        rect((4,8,77,77),INK,11,4)
        rect((2,1,73,69),GOLD,11,4)
        d.line((14,13,34,13),PAPER,5)
        label(d,38,37,value or name,32,58)
    elif kind=='glyph':
        rect((6,7,254,259),PAPER,4,3)
        for i in range(10,255,21):
            d.line((i,132,i+10,132),'#c5c3af',2)
            d.line((130,i,130,i+10),'#c5c3af',2)
        label(d,130,134,value or name,190,220,accent)
    else:
        label(d,w/2,h/2,value or name,56,w-14,accent)
    return a


def sprite(n,accent):
    return tile(n['kind'],n.get('label') or '',n.get('value') or '',accent)


def check_bounds(scene):
    for e in scene['events']:
        for t in [e['at'],e['at']+e.get('seconds',0)]:
            objects,_=state(scene,t)
            for n in objects.values():
                if not n['visible']:
                    continue
                w,h=sprite(n,INK).size
                if w/2>min(n['x'],W-n['x']) or n['y']-h/2<158 or n['y']+h/2>895:
                    raise ValueError(f"{scene['id']} {t:g}s：{n['id']} 超出安全画区")


def connector(d,nodes,e,p,accent):
    a,b=nodes[e['from']],nodes[e['to']]
    dx,dy=b['x']-a['x'],b['y']-a['y']
    length=math.hypot(dx,dy)
    if not length:
        raise ValueError('箭头两端坐标重合')
    ux,uy=dx/length,dy/length
    def edge(n):
        w,h=sprite(n,accent).size
        return min(w/(2*abs(ux)+1e-8),h/(2*abs(uy)+1e-8))+16
    start=edge(a)
    distance=length-start-edge(b)
    if distance<48:
        raise ValueError('连线过短：'+e['from']+' → '+e['to'])
    def point(z,side=0):
        return a['x']+ux*(start+z)-uy*side,a['y']+uy*(start+z)+ux*side
    color=accent if dx>=0 else HOT
    d.line([point(0),point(distance)],'#d5ceba',6)
    z=distance*ease(min(1,p*3.8))
    d.line([point(0),point(z)],color,7)
    d.polygon([point(z),point(z-30,17),point(z-30,-17)],color)
    x,y=point(distance*(.08+.84*ease((p-.08)/.84)))
    d.rounded_rectangle((x-42,y-29,x+42,y+29),6,GOLD,INK,5)
    d.line([(x-40,y-25),(x,y+6),(x+40,y-25)],INK,5)
    mx,my=point(distance*.5)
    label(d,mx,my-90,e.get('label'),48,max(145,distance-10),color)


@functools.lru_cache(1)
def paper():
    grain=np.random.default_rng(35).integers(-4,5,(H,W,1),dtype=np.int16)
    pixels=(np.array([251,246,231])+grain).astype('uint8')
    return Image.fromarray(pixels)


def reveal_node(canvas,img,n,x,y):
    """Finish one horizontal band before moving to the next caption line."""
    w,h=img.size
    breaks={'computer':(253,310), 'server':(253,310), 'bit':(150,)}
    if n.get('value'):
        breaks['box']=(98,)
    top=0
    for bottom in (*breaks.get(n['kind'],()),h):
        if n['reveal']*h<bottom:
            break
        top=bottom
    if top:
        strip=img.crop((0,0,w,top))
        canvas.paste(strip,(x,y),strip)
    if top==h:
        return None
    u=(n['reveal']*h-top)/(bottom-top)
    cut=round(w*ease(u))
    if cut:
        strip=img.crop((0,top,cut,bottom))
        canvas.paste(strip,(x,y+top),strip)
    if 0<cut<w:
        return x+cut,y+top+int((.56+.12*math.sin(4*math.pi*u))*(bottom-top))


def frame(doc,scene,t,subtitles=False):
    canvas=paper().copy()
    d=ImageDraw.Draw(canvas)
    accent=PALETTE.get(doc['episode'][0],INK)
    label(d,240,87,os.environ.get('EXPLAIN_BRAND','多趣漫画')+'  /  '+doc['episode'],37,390,accent)
    label(d,1120,84,scene['title'],59,1260)
    d.line((77,150,1843,150),INK,4)
    d.line((77,150,77+1766*t/scene['duration'],150),accent,10)
    objects,paths=state(scene,t)
    tip=None
    for n in objects.values():
        if not n['visible']:
            continue
        img=sprite(n,accent)
        w,h=img.size
        x,y=round(n['x']-w/2),round(n['y']-h/2)
        if n['glow']:
            pad=round(12*n['glow'])
            d.rounded_rectangle((x-pad,y-pad,x+w+pad,y+h+pad),18,'#ffe5a1',HOT,4)
        if n['reveal']<1:
            tip=reveal_node(canvas,img,n,x,y)
        else:
            canvas.paste(img,(x,y),img)
    for e,p in paths:
        connector(d,objects,e,p,accent)
    if tip is not None:
        tx,ty=tip
        dx=1 if tx<W-105 else -1
        d.polygon([tip,(tx+dx*15,ty-35),(tx+dx*35,ty-15)],INK)
        d.line((tx+dx*25,ty-25,tx+dx*88,ty-88),INK,30)
        d.line((tx+dx*25,ty-25,tx+dx*88,ty-88),GOLD,19)
    if subtitles:
        for a,b,text in scene['cues']:
            if a<=t<b:
                label(d,960,986,text,47,1770)
                break
    return canvas
