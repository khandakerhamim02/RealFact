import argparse,csv,re,time
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup
from openpyxl import Workbook
from openpyxl.styles import Font,PatternFill,Alignment
from openpyxl.utils import get_column_letter
UA='TruthGardAcademicResearchCollector/1.0 (polite academic research)'
def clean(s): return re.sub(r'\\s+',' ',s or '').strip()
def fetch(url,session):
 p=urlparse(url); robots=f'{p.scheme}://{p.netloc}/robots.txt'; rp=RobotFileParser(); rp.set_url(robots)
 try:
  rp.read()
  if not rp.can_fetch(UA,url): return {'fetch_status':'SKIPPED_ROBOTS'}
 except Exception: return {'fetch_status':'SKIPPED_ROBOTS_UNCONFIRMED'}
 try:
  r=session.get(url,timeout=20,headers={'User-Agent':UA}); out={'http_status':r.status_code,'final_url':r.url}
  if r.status_code!=200: out['fetch_status']=f'HTTP_{r.status_code}'; return out
  soup=BeautifulSoup(r.text,'html.parser')
  for t in soup(['script','style','noscript','svg']): t.decompose()
  title=clean(soup.title.get_text(' ',strip=True)) if soup.title else ''
  desc=''
  for sel in ['meta[name="description"]','meta[property="og:description"]']:
   tag=soup.select_one(sel)
   if tag and tag.get('content'): desc=clean(tag['content']); break
  date=''
  for sel in ['meta[property="article:published_time"]','meta[name="date"]','time[datetime]']:
   tag=soup.select_one(sel)
   if tag: date=clean(tag.get('content') or tag.get('datetime') or tag.get_text(' ',strip=True))
   if date: break
  paras=[clean(x.get_text(' ',strip=True)) for x in soup.find_all('p')]
  excerpt=clean(' '.join(x for x in paras if len(x)>40)[:500])
  out.update(fetch_status='OK',page_title=title,meta_description=desc,published_date=date,short_excerpt=excerpt); return out
 except requests.RequestException as e: return {'fetch_status':'FETCH_ERROR','error':str(e)[:250]}
def main():
 ap=argparse.ArgumentParser(); ap.add_argument('--input',default='data/claims_input.csv'); ap.add_argument('--output',default='data/claims_collected.xlsx'); ap.add_argument('--delay',type=float,default=3); a=ap.parse_args()
 p=Path(a.input)
 if not p.exists(): raise SystemExit(f'CSV not found: {p}')
 with p.open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
 if not rows: raise SystemExit('CSV is empty')
 required={'claim_id','claim','expected_label','source_type','source_url','fact_check_url'}
 missing=required-set(rows[0])
 if missing: raise SystemExit('Missing columns: '+', '.join(sorted(missing)))
 sess=requests.Session(); cache={}; result=[]
 for i,row in enumerate(rows,1):
  rec=dict(row)
  for field,prefix in [('source_url','source'),('fact_check_url','fact_check')]:
   url=(row.get(field) or '').strip()
   if not url: rec[prefix+'_fetch_status']='NOT_PROVIDED'; continue
   if url not in cache: print(f'[{i}/{len(rows)}] Fetching {url}',flush=True); cache[url]=fetch(url,sess); time.sleep(max(2,a.delay))
   for k,v in cache[url].items(): rec[prefix+'_'+k]=v
  rec['label_review_status']='MANUAL_GOLD_LABEL_VERIFICATION_REQUIRED'; result.append(rec)
 wb=Workbook(); ws=wb.active; ws.title='Claims'; headers=list(dict.fromkeys(k for x in result for k in x)); ws.append(headers)
 for x in result: ws.append([x.get(h,'') for h in headers])
 ws.freeze_panes='A2'; ws.auto_filter.ref=ws.dimensions
 for c in ws[1]: c.font=Font(bold=True,color='FFFFFF'); c.fill=PatternFill('solid',fgColor='1F4E78'); c.alignment=Alignment(wrap_text=True,vertical='top')
 for i,h in enumerate(headers,1): ws.column_dimensions[get_column_letter(i)].width=min(max(len(h)+2,14),40)
 for row in ws.iter_rows(min_row=2):
  for c in row: c.alignment=Alignment(wrap_text=True,vertical='top')
 Path(a.output).parent.mkdir(parents=True,exist_ok=True); wb.save(a.output); print(f'Saved {len(result)} rows to {a.output}')
 print('Fetched metadata/excerpts are not proof. Manually verify each claim and expected label.')
if __name__=='__main__': main()
