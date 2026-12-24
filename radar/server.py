import os
from pathlib import Path
root=Path(__file__).resolve().parent
def load_environment():
 for line in (root/'.env').read_text('utf-8').splitlines() if (root/'.env').is_file() else []:
  key,separator,value=line.partition('=')
  if separator and key.strip() and not key.strip().startswith('#'):
   os.environ.setdefault(key.strip(),value.strip().strip('"\''))
load_environment()
import channels
import csv,hashlib,json,re,subprocess,time,threading,urllib.request as http,webbrowser,sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlparse,parse_qs,quote
host='127.0.0.1:18737'
allowed_hosts=(host,'localhost:18737')
site='https://simprice.cn/broadband/city/zhengzhou.html'
base=os.environ.get('XHS_MCP_URL','http://127.0.0.1:18060').rstrip('/')
lock=threading.Lock()
source_names={'xhs':'小红书','official':'运营商官网','ads':'渠道报价','dy':'抖音'}
source_keys={v:k for k,v in source_names.items()}
keywords=['宽带','联通','移动','电信','千兆','套餐','租房','单宽','融合','校园','安装','流量','5G','资费','广电','装机','携转','企业','1000M']
def now_iso():
 return datetime.now().astimezone().isoformat(timespec='seconds')
def rows(name):
 with (root/'data'/name).open(encoding='utf-8-sig') as f:return list(csv.reader(f))[1:]
def ad(id,title,cost,unit,fee,duration,date):
 return dict(id=id,title=title,src='渠道报价',tag='渠道广告',date=date,url=site,info=f'报价 {cost} 元/{unit}　安装费 '+('未注明' if fee in [None,''] else str(fee)+' 元')+'　期限 '+str(duration or '未注明'))
history=[dict(id=u.split('/')[-1],title=t,src='小红书',tag=e,date=d,url=u,info=f'{a} · {b}　关联检索词：{k}'+('　可见评论 '+n+' 条' if n else '')) for a,b,t,e,d,n,k,u in rows('leads.csv')]
history.sort(key=lambda x:x['date'],reverse=True)
prices=[ad(r[1],r[3],r[6],r[7],r[10],r[9],r[0]) for r in rows('ads.csv')]
history=history[:2]+prices[:1]+history[2:3]+prices[1:2]+history[3:]+prices[2:]
history[3:3]=channels.official()[:1]
def douyin_history():
 path=root/'data'/'douyin.csv'
 if not path.is_file():return []
 out=[]
 for row in rows('douyin.csv'):
  if len(row)<9:continue
  d,t,a,like,comment,share,collect,area,kw=[str(v).strip() for v in row[:9]]
  if not t:continue
  out.append(dict(id='dy-'+hashlib.sha256((t+a).encode('utf-8')).hexdigest()[:16],title=t,src='抖音',tag='短视频文案',date=d,
   url='https://www.douyin.com/search/'+quote(kw or t[:20]),
   info=f'互动 点赞 {like}　评论 {comment}　分享 {share}　收藏 {collect}　账号 {a}　地域 {area}　监测关键词 {kw}',
   metrics=dict(likes=like,comments=comment,shares=share,collects=collect),author=a,area=area,query=kw))
 return out
history.extend(channels.official()[1:])
history=douyin_history()+history
def topic_of(title):
 t=str(title or '')
 if t.startswith('河南移动宽带 ·'):return '宽带装机'
 if re.search(r'企业|商务|专线|写字楼|公司',t):return '政企服务'
 if re.search(r'校园|大学|郑大',t):return '校园市场'
 if re.search(r'融合|套餐|携转|流量|老号|降档|升级|号码',t):return '融合与套餐'
 if re.search(r'宽带|单宽|装机|千兆|装网|租房',t):return '宽带装机'
 return '其他话题'
def norm_item(x,q='',collected=''):
 sim=bool(x.get('sim',False))
 item=dict(id=str(x.get('id','')),title=str(x.get('title','')),src=str(x.get('src','')),tag=str(x.get('tag','')),
  date=str(x.get('date','') or ''),url=str(x.get('url','') or ''),info=str(x.get('info','') or ''),summary=str(x.get('info','') or ''),
  topic=topic_of(x.get('title','')),sim=sim,isDemo=sim,collectedAt=collected or x.get('collectedAt') or '',query=q or x.get('query',''))
 if x.get('metrics'):item['metrics']=dict(x['metrics'])
 if x.get('author'):item['author']=str(x['author'])
 if x.get('area'):item['area']=str(x['area'])
 return item
feed_lock=threading.Lock()
feed_store={}
recent_searches=[]
def remember_items(items,q=''):
 collected=now_iso()
 with feed_lock:
  for raw in items:
   if raw.get('sim'):continue
   item=norm_item(raw,q,collected)
   key=f"{item['src']}|{item['id'] or item['url'] or item['title']}"
   if not item['query'] and key in feed_store:item['query']=feed_store[key]['query']
   feed_store[key]=item
  if len(feed_store)>3000:
   for key in sorted(feed_store,key=lambda k:feed_store[k]['collectedAt'])[:len(feed_store)-3000]:feed_store.pop(key,None)
for _row in history:
 _item=norm_item(_row,collected=_row.get('date') or '')
 feed_store[f"{_item['src']}|{_item['id'] or _item['title']}"]=_item
del _row,_item
def stats_for(items):
 topics=Counter(x['topic'] for x in items)
 words=Counter()
 for x in items:
  for w in keywords:
   if w in x['title']:words[w]+=1
 by_source=Counter(x['src'] for x in items)
 return dict(topics=[dict(name=k,count=v) for k,v in topics.most_common()],
  keywords=[dict(word=k,count=v) for k,v in words.most_common(12)],
  bySource={k:by_source.get(k,0) for k in source_names.values()})
def search(source,q):
 if source=='ads':
  s=subprocess.check_output(['curl.exe','-fsSL','--max-time','23',site],timeout=26).decode()
  data=json.JSONDecoder().raw_decode(s.split('var BROADBAND_PRODUCTS = ',1)[1])[0]
  date=re.search('name="dateUpdate" content="([0-9-]+)"',s)[1]
  words=re.sub('郑州市?|宽带|套餐|中国',' ',q).lower().split()
  return [ad(x['id'],x['name'],x['price'],x['price_unit'],x['install_fee'],x['duration'],date) for x in data if all(w in (x['name']+x['carrier']+('融合' if x['is_fusion'] else '单宽')).lower() for w in words)]
 if source!='xhs':raise ValueError()
 if not lock.acquire(False):raise RuntimeError('正在检索小红书，请稍后再试')
 try:
  try:http.urlopen(base+'/health',timeout=2).close()
  except OSError:
   executable=os.environ.get('XHS_MCP_EXECUTABLE')
   if not executable:
    candidates=[root/'bin'/'mcp.exe',root/'mcp.exe',root.parent/'monitor-trial'/'mcp.exe']
    executable=next((str(path) for path in candidates if path.is_file()),'')
   if executable:
    environment=os.environ.copy()
    cookie_path=root/'cookies.json'
    if not cookie_path.is_file() and (root.parent/'monitor-trial'/'cookies.json').is_file():
     cookie_path=root.parent/'monitor-trial'/'cookies.json'
    environment.setdefault('COOKIES_PATH',str(cookie_path))
    subprocess.Popen([executable,'-port','127.0.0.1:18060'],cwd=str(Path(executable).resolve().parent),env=environment,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    time.sleep(2)
  req=http.Request(base+'/api/v1/feeds/search',json.dumps(dict(keyword=q,filters=dict(sort_by='最新'))).encode(),{'Content-Type':'application/json'})
  with http.urlopen(req,timeout=90) as res:feeds=json.load(res)['data']['feeds']
  out={}
  for x in feeds:
   i=x.get('id','')
   if not re.fullmatch('[a-f0-9]{24}',i):continue
   n=x['noteCard']
   t=re.sub(r'1[3-9]\d{9}','[联系方式]',n.get('displayTitle') or '无标题笔记')
   out[i]=dict(id=i,title=t,src='小红书',tag='仅标题',date='',info='检索词：'+q+'　评论 '+str(n.get('interactInfo',{}).get('commentCount','未知')),url='https://www.xiaohongshu.com/explore/'+i)
  return list(out.values())
 finally:lock.release()
def mcp_online():
 try:
  with http.urlopen(base+'/health',timeout=2) as res:return res.status==200
 except Exception:return False
def run_one(src,q,paid=False):
 if src=='dy':return channels.douyin(q,paid)
 if src=='official':return channels.official(q)
 return search(src,q)
def multi_search(q,sources,paid=False):
 results={};errors={};order=['xhs','official','ads','dy']
 selected=[s for s in order if s in sources]
 def job(src):
  try:return src,run_one(src,q,paid),None
  except RuntimeError as e:return src,[],str(e)
  except Exception:return src,[],'来源连接失败，请检查网络或登录状态'
 with ThreadPoolExecutor(max_workers=len(selected) or 1) as pool:
  for src,items,err in pool.map(job,selected):
   if err:errors[src]=err;results[src]=[]
   else:results[src]=items
 merged=[]
 for src in selected:merged.extend(results[src])
 remember_items(merged,q)
 collected=now_iso()
 all_items=[norm_item(x,q,collected) for src in selected for x in results[src]]
 status_parts=[f"{source_names[s]} {len(results[s])} 条" if s not in errors else f"{source_names[s]} · {errors[s]}" for s in selected]
 summary=dict(q=q,time=time.strftime('%Y-%m-%d %H:%M:%S'),count=len(all_items),sources=selected,status='　·　'.join(status_parts))
 with feed_lock:
  recent_searches.insert(0,summary)
  del recent_searches[15:]
 return dict(q=q,items=all_items,
  results={s:dict(count=len(results[s]),items=[norm_item(x,q,now_iso()) for x in results[s]]) for s in selected},
  errors=errors,statusText=summary['status'],
  douyinUrl='https://www.douyin.com/search/'+quote(q),
  searchedAt=summary['time'])
class Handler(BaseHTTPRequestHandler):
 def reply(self,obj,kind='application/json',status=200):
  data=obj if isinstance(obj,bytes) else json.dumps(obj,ensure_ascii=False).encode('utf-8')
  self.send_response(status);self.send_header('Content-Type',kind+'; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
 def host_ok(self):
  return self.headers.get('Host') in allowed_hosts
 def api_ok(self):
  if not self.host_ok() or self.headers.get('Sec-Fetch-Site')=='cross-site':return False
  origin=self.headers.get('Origin')
  if not origin:return True
  try:
   u=urlparse(origin)
   return u.scheme in ('http','https') and u.hostname in ('127.0.0.1','localhost') and not u.username and not u.password
  except Exception:return False
 def read_json(self):
  try:length=int(self.headers.get('Content-Length') or 0)
  except ValueError:return None,413
  if length<0 or length>16384:return None,413
  if length==0:return {},200
  try:return json.loads(self.rfile.read(length).decode('utf-8')),200
  except Exception:return None,400
 def api_get(self,path,params):
  if path=='/api/status':
   with feed_lock:
    items=list(feed_store.values());recent=list(recent_searches)
   st=stats_for(items)
   return self.reply(dict(ok=True,service='shenglan-radar',name='声澜 · 郑州舆情监测台',time=now_iso(),url='http://'+host,
    channels=dict(xhsMcp=mcp_online(),official=True,ads=True,dyPaid=channels.enabled()),
    counts=dict(total=len(items),bySource=st['bySource']),stats=st,recentSearches=recent))
  if path=='/api/feed':
   q=(params.get('q') or [''])[0].strip()[:60]
   src=(params.get('source') or [''])[0].strip()
   src_name=source_names.get(src,src)
   try:limit=min(500,max(1,int((params.get('limit') or ['200'])[0])))
   except ValueError:limit=200
   try:offset=max(0,int((params.get('offset') or ['0'])[0]))
   except ValueError:offset=0
   words=[w.lower() for w in re.split(r'\s+',q) if w]
   with feed_lock:all_items=list(feed_store.values())
   def match(x):
    if src_name and x['src']!=src_name:return False
    hay=f"{x['title']} {x['info']} {x['tag']} {x['topic']}".lower()
    return all(w in hay for w in words)
   filtered=sorted((x for x in all_items if match(x)),key=lambda x:x.get('collectedAt') or '',reverse=True)
   st=stats_for(filtered)
   return self.reply(dict(items=filtered[offset:offset+limit],total=len(filtered),limit=limit,offset=offset,stats=st,fetchedAt=now_iso(),sourceCounts={k:sum(1 for x in filtered if x['src']==k) for k in source_names.values()}))
  return self.reply(dict(error='未找到接口'),status=404)
 def api_post(self,path):
  data,status=self.read_json()
  if data is None:return self.reply(dict(error='请求体过大或 JSON 格式无效'),status=status)
  if path=='/api/search':
   if not isinstance(data,dict):return self.reply(dict(error='请求格式无效'),status=400)
   q=str(data.get('q') or '').strip()
   if not 0<len(q)<=60:return self.reply(dict(error='关键词长度需为 1–60 个字符'),status=400)
   raw_sources=data.get('sources')
   if raw_sources is None:
    single=str(data.get('source') or 'all').strip()
    raw_sources=['xhs','official','ads'] if single=='all' else [single]
   if not isinstance(raw_sources,list) or not raw_sources:return self.reply(dict(error='请至少选择一个搜索来源'),status=400)
   selected=list(dict.fromkeys(str(s).strip() for s in raw_sources if str(s).strip() in source_names))
   if not selected:return self.reply(dict(error='搜索来源仅支持 xhs、official、ads、dy'),status=400)
   result=multi_search(q,selected,paid=data.get('paid') is True)
   return self.reply(result)
  return self.reply(dict(error='未找到接口'),status=404)
 def do_GET(self):
  parsed=urlparse(self.path);path=parsed.path
  if path.startswith('/api/'):
   if not self.api_ok():return self.send_error(403)
   return self.api_get(path,parse_qs(parsed.query))
  if not self.host_ok():return self.send_error(403)
  if path=='/channels':return self.reply(dict(dy=channels.enabled()))
  if path=='/history':return self.reply(history)
  if path in ['/','/icons.js']:return self.reply((root/('index.html' if path=='/' else 'icons.js')).read_bytes(),'text/html' if path=='/' else 'application/javascript')
  self.send_error(404)
 def do_POST(self):
  path=urlparse(self.path).path
  if path.startswith('/api/'):
   if not self.api_ok():return self.send_error(403)
   return self.api_post(path)
  if self.headers.get('Origin')!='http://'+host or self.headers.get('Host')!=host or path!='/search':return self.send_error(403)
  try:
   length=int(self.headers.get('Content-Length') or 0)
   if length<0 or length>16384:raise ValueError()
   data=json.loads(self.rfile.read(length).decode('utf-8'))
   q=data['q'].strip()
   if not 0<len(q)<=60:raise ValueError()
   src=data['source']
   if src=='dy':result=dict(items=channels.douyin(q,data.get('paid')))
   elif src=='official':result=dict(items=channels.official(q))
   else:result=dict(items=search(src,q))
  except RuntimeError as e:result=dict(error=str(e))
  except Exception:result=dict(error='来源连接失败，请检查网络或登录状态')
  self.reply(result)
if __name__=='__main__':
 try:server=ThreadingHTTPServer(('127.0.0.1',18737),Handler)
 except OSError:
  if '--open' in sys.argv:webbrowser.open('http://'+host)
  sys.exit()
 if '--open' in sys.argv:webbrowser.open('http://'+host)
 server.serve_forever()
