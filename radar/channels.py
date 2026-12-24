import os, re, json, subprocess, html, hashlib, shutil
from pathlib import Path
root=Path(__file__).resolve().parent
url='https://www.ha.10086.cn/shop/bandReserve/disIndex'
cli=Path(os.environ.get('FEEDMCP_CLI',root/'node_modules/feedmcp/src/cli.js'))
reference=(root/'data'/'official.txt').read_text('utf-8-sig').splitlines()[1:9]

def official(q=None):
    terms=reference
    if q:
        raw=subprocess.check_output(['curl.exe','-fsSL','--max-time','22',url],timeout=25).decode()
        part=raw.split('<h4>活动说明</h4>')[-1].split('</div>',1)[0]
        terms=[html.unescape(re.sub('<[^>]*>','',t)).strip() for t in re.findall(r'<p[^>]*>(.*?)</p>',part,re.S)]
        if len(terms)<3 or '活动说明</h4>' not in raw:
            raise RuntimeError('河南移动页面结构变化，未取得活动说明')
    words=re.sub('郑州市?|河南省?|中国|移动|官网|活动|宽带|套餐',' ',q or '').lower().split()
    result=[]
    for line in terms:
        t=re.sub(r'^\d+、','',line)
        if not all(w in t.lower() for w in words):continue
        tag='官网存档' if not q else ('与存档相同' if line in reference else '与存档有差异')
        result.append(dict(id='ha-'+hashlib.sha256(line.encode()).hexdigest()[:16],src='运营商官网',title='河南移动宽带 · '+t[:36]+('…' if len(t)>36 else ''),info=line+'　仅适用该预约页活动。对照快照为 2026-12-23。',tag=tag,date='' if q else '存档 2026-12-23',url=url))
    return result

def enabled():
    return bool(os.getenv('FEEDMCP_API_KEY')) and cli.is_file() and shutil.which(os.environ.get('NODE_EXECUTABLE','node')) is not None

def douyin(q,confirmed):
    if not enabled() or confirmed is not True:
        raise RuntimeError('未配置付费搜索或未确认，请使用抖音站内搜索')
    try:
        raw=subprocess.check_output(['node',str(cli),'call','douyin.videos.search','-p','keyword='+q,'-p','sort=latest','--max-price','0.03'],timeout=45,stderr=subprocess.DEVNULL)
        items=json.loads(raw)['data']['items']
    except Exception:
        raise RuntimeError('抖音接口未返回可用数据，请核对账户和账单')
    out=[]
    for x in items:
        i=str(x.get('id') or x.get('aweme_id') or x.get('video_id') or '')
        if not re.fullmatch(r'\d{10,25}',i):continue
        t=str(x.get('title') or x.get('desc') or x.get('text') or '抖音视频')
        out.append(dict(id='dy-'+i,src='抖音',title=re.sub(r'1[3-9]\d{9}','[联系方式]',t[:120]),tag='视频文案',date='',info='检索词：'+q,url='https://www.douyin.com/video/'+i))
    if items and not out:raise RuntimeError('未识别视频编号，请检查接口格式')
    return out
