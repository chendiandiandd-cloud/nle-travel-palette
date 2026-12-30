"""Single offline entry point. All paths belong to the current job."""
import sys
sys.dont_write_bytecode=True
import argparse
import json
import math
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from functools import lru_cache
from PIL import Image, ImageOps
import effect
from check_font_glyphs import check_text_coverage

ASSETS=Path(__file__).resolve().parents[1]/'assets'
RULES=json.loads((ASSETS/'config.json').read_text(encoding='utf-8'))
BASE=Path.cwd().resolve()
class Problem(Exception):
    def __init__(self,code,message,remedy,**details):
        self.data=dict(code=code,message=message,remedy=remedy,details=details)

def ensure(ok,msg,fix='核对参数及输入文件。',**data):
    if not ok: raise Problem('bad_request',msg,fix,**data)

def local(v,write=False):
    ensure(isinstance(v,str) and v.strip() and '\\' not in v,'请提供工作区相对路径。')
    p=Path(v)
    ensure(not p.is_absolute() and '..' not in p.parts and ':' not in v,'仅接受工作区内的相对路径。')
    p=(BASE/p).resolve()
    ensure(p!=BASE and BASE in p.parents,'文件不在本次工作区内。')
    if write:
        ensure(ASSETS.parent not in p.parents and p!=ASSETS.parent,'请选择独立的输出目录。')
        p.mkdir(exist_ok=True,parents=True)
    else:ensure(p.is_file(),'缺少输入。','请重新投放素材后再运行。')
    return p

def decoded_photo(p):
    with Image.open(p) as im:
        ensure(im.width*im.height<60000000,'输入图片过大。','请使用不超过六千万像素的照片。')
        im.draft('RGB',(1920,1920))
        im=ImageOps.exif_transpose(im)
        im.thumbnail((2400,2400),Image.Resampling.LANCZOS)
        return im.convert('RGB')

class Movie:
    def __init__(self,p,d,count):
        d.mkdir()
        subprocess.run(['ffmpeg','-hide_banner','-nostdin','-loglevel','error','-protocol_whitelist','file,pipe',
            '-threads','1','-i',str(p),'-map','0:v:0','-vf','fps=30,scale=1080:1080:force_original_aspect_ratio=decrease:force_divisible_by=2',
            '-an','-frames:v',str(count),'-q:v','2','-threads','1',str(d/'%05d.jpg')],
            shell=False,check=True,stderr=subprocess.PIPE,stdout=subprocess.DEVNULL)
        self.files=sorted(d.glob('*.jpg'))
        ensure(self.files,'输入视频没有可解码画面。','请更换本地视频素材。')
    @lru_cache(maxsize=6)
    def at(self,n):
        with Image.open(self.files[max(0,int(n))%len(self.files)]) as im:return im.convert('RGB')

def render(out,cfg,tmp):
    s=RULES
    ensure(isinstance(cfg,dict),'配置必须是 JSON 对象。')
    ensure(set(cfg)<=set(s['keys']),'存在未定义的选项。','按输入说明删除不支持的字段。')
    raw=cfg.get('inputs')
    ensure(isinstance(raw,list) and 0<len(raw)<=s['slots'],'输入数量不正确。','请按模板槽位数量传入素材。',slots=s['slots'])
    ensure(len(raw)==s['slots'] or cfg.get('cycle') is True,'素材数不足。','补齐素材，或在允许复用时设置 cycle 为 true。',slots=s['slots'])
    paths=[local(p) for p in raw]
    custom=cfg.get('words',[])
    ensure(isinstance(custom,list) and len(custom)<=len(s['words']) and all(isinstance(t,str) and len(t)<=240 for t in custom),'请按顺序传入短文案数组。')
    words=custom+s['words'][len(custom):]
    if words:
        missing=check_text_coverage(''.join(words),[ASSETS/'font.ttf'])
        if missing:raise Problem('glyph_missing','字体缺少部分字符。','将缺字替换为形近常用字。',missing=missing)
        cfg['words']=words
    if 'eyes' in cfg:
        pts=cfg['eyes']
        ensure(isinstance(pts,list) and len(pts)==2 and all(isinstance(p,list) and len(p)==4 and all(isinstance(x,(int,float)) and 0<=x<=1 for x in p) and p[0]<p[2] for p in pts),'每张人像需要从左到右的两眼归一化坐标。')
    if 'stamps' in cfg:
        ensure(isinstance(cfg['stamps'],list) and len(cfg['stamps'])<=5 and all(a in ['pet','person','food','bike','sky'] for a in cfg['stamps']),'贴纸类型无效。')
    audio=local(cfg['audio']) if cfg.get('audio') else None
    if audio:ensure(audio.suffix.lower() in {'.aac','.mp3','.m4a','.wav','.flac','.ogg','.mp4','.mov'},'不支持的音轨格式。')
    images=[];cache={};looped=[]
    for i in range(s['slots']):
        p=paths[i%len(paths)]
        if p.suffix.lower() in ['.mov','.mp4','.m4v','.webm','.mkv']:
            limit=s['decode'][i]
            ensure(limit>0,'该槽位只接收照片。','请选择一张清晰的静态照片。',slot=i+1)
            if p not in cache:cache[p]=Movie(p,tmp/str(i),max(s['decode'][j] for j in range(s['slots']) if paths[j%len(paths)]==p))
            if len(cache[p].files)<limit:looped.append(i+1)
        elif p not in cache:
            ensure(p.suffix.lower() in ['.jpg','.jpeg','.png','.webp','.bmp','.tif','.tiff'],'不支持这种输入格式。')
            cache[p]=decoded_photo(p)
        images.append(cache[p])
    w,h=s['size'];fps=s['fps'];n=s['frames']
    qa=out/'qa_keyframes.png';mp4=out/'result.mp4'
    final=tmp/'result.mp4'
    cmd=['ffmpeg','-loglevel','error','-nostdin','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-r',str(fps),'-i','pipe:0']
    if audio:cmd+=['-protocol_whitelist','file,pipe','-i',str(audio),'-map','0:v:0','-map','1:a:0','-af','apad','-c:a','aac','-b:a','192k']
    else:cmd+=['-an']
    cmd+=['-t',str(n/fps),'-c:v','libx264','-pix_fmt','yuv420p','-threads','2','-preset','veryfast','-crf','18','-movflags','+faststart',str(final)]
    key=s['qa'];bw,bh=(300,math.ceil(300*h/w)) if w>=h else (math.ceil(300*w/h),300)
    sheet=Image.new('RGB',(bw*3,bh*2),'#191919')
    with (tmp/'encode.log').open('wb') as log:
        proc=subprocess.Popen(cmd,shell=False,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=log)
        try:
            for f in range(n):
                im=effect.render(f,images,cfg,ASSETS)
                ensure(im.size==(w,h),'画布尺寸异常。')
                if im.mode!='RGB':im=im.convert('RGB')
                if f in key:
                    i=key.index(f);sheet.paste(im.resize((bw,bh),Image.Resampling.LANCZOS),((i%3)*bw,(i//3)*bh))
                proc.stdin.write(im.tobytes())
            proc.stdin.close()
            if proc.wait()!=0:raise RuntimeError('encode')
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
    ensure(final.stat().st_size>500,'导出失败。')
    sheet.save(tmp/'qa.png')
    (tmp/'qa.png').replace(qa)
    final.replace(mp4)
    return dict(status='success',artifact=dict(relative_path=str(mp4.relative_to(BASE)),mime_type='video/mp4'),qa=dict(keyframes_relative_path=str(qa.relative_to(BASE))),
        checks=dict(glyph_coverage='ok',external_network_urls=0,frames=n,fps=fps,size=[w,h],audio=bool(audio),inputs=len(raw),slots=s['slots'],cycled=len(raw)<s['slots'],looped_video_slots=looped),visual_review='not_performed')

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--out',required=True);p.add_argument('--config-json',required=True)
    try:
        opts=p.parse_args();cfg=json.loads(opts.config_json);out=local(opts.out,True)
        with TemporaryDirectory(dir=out) as t:report=render(out,cfg,Path(t))
    except Problem as e:report=dict(status='failed',error=e.data)
    except (json.JSONDecodeError,SystemExit):
        report=dict(status='failed',error=dict(code='config',message='命令或 JSON 格式错误。',remedy='检查引号和字段。',details={}))
    except Exception as e:
        report=dict(status='failed',error=dict(code='render',message='无法解码或完成合成。',remedy='核对本地素材可读性、音轨和编码环境。',details={'type':type(e).__name__}))
    print(json.dumps(report,ensure_ascii=False))
    return 0 if report['status']=='success' else 1
if __name__=='__main__':sys.exit(main())
