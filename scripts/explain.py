"""Build reviewable educational clips, keeping editable inputs separate from output."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile
import wave

import numpy as np
from PIL import Image

from check import validate
from render import check_bounds, frame, FPS, W, H

ROOT=Path(__file__).resolve().parents[1]
STORY=Path(os.environ.get('STORY_TOOL',str(Path.home()/'.codex/skills/story-to-animation/scripts/story.py')))


def save(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def check(doc,full=False):
    validate(doc)
    if not doc['scenes'] or not doc['episode'].strip():
        raise ValueError('必须填写集号和至少一个镜头')
    total=sum(s['duration'] for s in doc['scenes'])
    if full and not 300<=total<=480:
        raise ValueError(f'正片应为 300～480 秒，目前 {total} 秒')
    for s in doc['scenes']:
        if not s['cues'] or not s['events']:
            raise ValueError(s['id']+' 缺少字幕或动作')
        check_bounds(s)
        for event in s['events']:
            when=event['at']+event.get('seconds',0)/2
            try:
                frame(doc,s,when)
            except ValueError as err:
                raise ValueError(f"{s['id']} {when:g}s: {err}") from err
        for start,end,_ in s['cues']:
            frame(doc,s,(start+end)/2,True)
    return total


def encode(doc,output):
    cmd=['ffmpeg','-nostdin','-v','error','-f','rawvideo','-pix_fmt','rgb24',
         '-s',f'{W}x{H}','-r',str(FPS),'-i','-','-an','-c:v','libx264',
         '-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',output]
    with sp.Popen(cmd,stdin=sp.PIPE) as proc:
        for s in doc['scenes']:
            for i in range(FPS*s['duration']):
                proc.stdin.write(frame(doc,s,i/FPS).tobytes())
        proc.stdin.close()
        if proc.wait():
            raise ValueError('FFmpeg 导出失败')


def stamp(t):
    minutes,ms=divmod(round(t*1000),60000)
    return f'{minutes//60:02}:{minutes%60:02}:{ms//1000:02},{ms%1000:03}'


def write_assets(doc,out,total):
    save(out/'storyboard.json',doc)
    title=doc['title']
    story={'title':title,'engine':doc.get('engine','qwen'),'voice':doc.get('voice','Tingting'),
           'instruct':doc.get('instruct','标准普通话，青年男声，温和清晰，耐心地讲解科学知识，语速适中。'),
           'video':'picture.mp4','effects':'effects.wav','cues':[]}
    script=['# '+title]
    publish=['# '+title,'目标观众：'+doc['audience']]
    effects=np.zeros(total*48000,np.float32)
    elapsed=0
    for s in doc['scenes']:
        script.append('## '+s['title'])
        publish.append(stamp(elapsed)[:8]+'  '+s['title'])
        for a,b,line in s['cues']:
            story['cues'].append([elapsed+a,elapsed+b,line])
            script.append(stamp(elapsed+a)+'  '+line)
        for e in s['events']:
            if e['action'] in ('隐藏','停顿'):
                continue
            pos=round((elapsed+e['at'])*48000)
            count=min(4400,len(effects)-pos)
            t=np.arange(count)/48000
            effects[pos:pos+count]+=.09*np.sin(t*2780)*np.exp(-65*t)
        elapsed+=s['duration']
    with wave.open(str(out/'effects.wav'),'wb') as f:
        f.setparams((1,2,48000,0,'NONE',''))
        f.writeframes((effects.clip(-.24,.24)*32767).astype('<i2').tobytes())
    save(out/'story.json',story)
    subs=[f'{i}\n{stamp(a)} --> {stamp(b)}\n{line}\n'
          for i,(a,b,line) in enumerate(story['cues'],1)]
    for file,rows in [('script.md',script),('publish.md',publish),
                      ('sources.md',doc['sources']),('subtitles.srt',subs)]:
        (out/file).write_text(('\n' if file.endswith('srt') else '\n\n').join(rows)+'\n',encoding='utf8')


def preview(doc,out):
    board=Image.new('RGB',(1280,180*len(doc['scenes'])))
    for j,s in enumerate(doc['scenes']):
        for i,r in enumerate((.12,.29,.50,.86)):
            shot=frame(doc,s,s['duration']*r,True)
            board.paste(shot.resize((320,180)),(i*320,j*180))
    board.save(out/'preview.jpg',quality=94)
    s=doc['scenes'][0]
    frame(doc,s,s['duration']*.29).save(out/'cover.jpg',quality=95)


def build(args):
    if args.command=='init':
        src=ROOT/'templates'/(args.template+'.json')
        args.path.mkdir(parents=True,exist_ok=False)
        shutil.copyfile(src,args.path/'storyboard.json')
        return
    doc=json.loads(args.path.read_text(encoding='utf8'))
    validate(doc)
    if args.scene:
        doc['scenes']=[s for s in doc['scenes'] if s['id']==args.scene]
        if not doc['scenes']:
            raise ValueError('未找到指定镜头')
    total=check(doc,args.full)
    print(f"{doc['episode']}：{len(doc['scenes'])} 个镜头，{total} 秒，{total*FPS} 帧")
    if args.command=='check':
        return
    out=args.out.resolve()
    if out.exists():
        raise ValueError(f'{out} 已存在，请更换 --out，保留旧版本')
    out.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work=Path(tmp)/'shot'
        work.mkdir()
        preview(doc,work)
        if args.command=='render':
            write_assets(doc,work,total)
            encode(doc,work/'picture.mp4')
            if args.mode!='silent':
                mode=args.mode
                cmd=[sys.executable,'-B',STORY,mode,'--project',work]
                if args.recording:
                    cmd+=['--recording',args.recording.resolve()]
                sp.run(cmd,check=True)
                package=work/'exports'/mode
                name={'post':'待配音','auto':'直接配音','mix':'录音合成'}[mode]
                shutil.copyfile(package/(name+'.mp4'),work/'final.mp4')
        work.rename(out)
    print(out)


def main():
    parser=argparse.ArgumentParser(description='画给你看：从分镜生成动画')
    sub=parser.add_subparsers(dest='command',required=True)
    init=sub.add_parser('init')
    init.add_argument('template',choices=sorted(p.stem for p in (ROOT/'templates').glob('*.json')))
    init.add_argument('path',type=Path)
    for command in ('check','preview','render'):
        p=sub.add_parser(command)
        p.add_argument('path',type=Path)
        p.add_argument('--scene',help='仅选指定镜头 id')
        p.add_argument('--full',action='store_true',help='要求总长为 5～8 分钟')
        if command!='check':
            p.add_argument('--out',type=Path,required=True)
    p.add_argument('--mode',choices=['post','auto','mix','silent'],default='post')
    p.add_argument('--recording',type=Path)
    args=parser.parse_args()
    if args.command=='render' and (args.mode=='mix')!=bool(args.recording):
        parser.error('仅 mix 模式使用且必须提供 --recording')
    try:
        build(args)
    except (OSError,ValueError,sp.CalledProcessError) as e:
        parser.error(str(e))


if __name__=='__main__':
    main()
