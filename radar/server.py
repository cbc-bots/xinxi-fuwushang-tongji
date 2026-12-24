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
import csv,json,re,subprocess,time,threading,urllib.request as http,webbrowser,sys
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
host='127.0.0.1:18737'
site='https://simprice.cn/broadband/city/zhengzhou.html'
base=os.environ.get('XHS_MCP_URL','http://127.0.0.1:18060').rstrip('/')
lock=threading.Lock()
def rows(name):
 with (root/'data'/name).open(encoding='utf-8-sig') as f:return list(csv.reader(f))[1:]
def ad(id,title,cost,unit,fee,duration,date):
 return dict(id=id,title=title,src='渠道报价',tag='渠道广告',date=date,url=site,info=f'报价 {cost} 元/{unit}　安装费 '+('未注明' if fee in [None,''] else str(fee)+' 元')+'　期限 '+str(duration or '未注明'))
history=[dict(id=u.split('/')[-1],title=t,src='小红书',tag=e,date=d,url=u,info=f'{a} · {b}　关联检索词：{k}'+('　可见评论 '+n+' 条' if n else '')) for a,b,t,e,d,n,k,u in rows('leads.csv')]
history.sort(key=lambda x:x['date'],reverse=True)
prices=[ad(r[1],r[3],r[6],r[7],r[10],r[9],r[0]) for r in rows('ads.csv')]
history=history[:2]+prices[:1]+history[2:3]+prices[1:2]+history[3:]+prices[2:]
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
    candidates=[root/'bin'/'mcp.exe',root/'mcp.exe']
    executable=next((str(path) for path in candidates if path.is_file()),'')
   if executable:
    environment=os.environ.copy()
    environment.setdefault('COOKIES_PATH',str(root/'cookies.json'))
    subprocess.Popen([executable,'-port','127.0.0.1:18060'],cwd=str(root),env=environment,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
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
history[3:3]=channels.official()[:1]
history.extend(channels.official()[1:])
class Handler(BaseHTTPRequestHandler):
 def reply(self,obj,kind='application/json'):
  data=obj if isinstance(obj,bytes) else json.dumps(obj).encode()
  self.send_response(200);self.send_header('Content-Type',kind+'; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
 def do_GET(self):
  if self.headers.get('Host')!=host:return self.send_error(403)
  if self.path=='/channels':return self.reply(dict(dy=channels.enabled()))
  if self.path=='/history':return self.reply(history)
  if self.path in ['/','/icons.js']:return self.reply((root/('index.html' if self.path=='/' else 'icons.js')).read_bytes(),'text/html' if self.path=='/' else 'application/javascript')
  self.send_error(404)
 def do_POST(self):
  if self.headers.get('Origin')!='http://'+host or self.headers.get('Host')!=host or self.path!='/search':return self.send_error(403)
  try:
   data=json.loads(self.rfile.read(min(1024,int(self.headers['Content-Length']))))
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
