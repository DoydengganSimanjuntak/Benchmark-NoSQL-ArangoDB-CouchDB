import csv, json, os, time, statistics, uuid, base64
from datetime import datetime
from urllib.request import Request, urlopen
from benchmark_config import ARANGO_URL, COUCH_URL, ARANGO_USER, COUCH_USER, DATASET_FILE, BATCH_SIZE, REPETITIONS, ARANGO_COLLECTION

def req(url, method='GET', headers=None, body=None, raw=None):
    h = dict(headers or {})
    if body is not None:
        raw = json.dumps(body).encode(); h['Content-Type']='application/json'
    with urlopen(Request(url, data=raw, headers=h, method=method), timeout=180) as r:
        return json.loads(r.read())

def pct(v,p):
    v=sorted(v); return v[max(0, __import__('math').ceil(p*len(v))-1)]

def main():
    with open(DATASET_FILE, encoding='utf-8') as f:
        docs=[json.loads(x) for x in f if x.strip()]
    assert len(docs)==100000 and BATCH_SIZE==1000 and REPETITIONS==3
    assert len({d['id'] for d in docs})==len(docs)
    token=req(ARANGO_URL+'/_open/auth','POST',body={'username':ARANGO_USER,'password':os.environ['ARANGO_PASSWORD']})['jwt']
    ah={'Authorization':'Bearer '+token}
    ch={'Authorization':'Basic '+base64.b64encode((COUCH_USER+':'+os.environ['COUCH_PASSWORD']).encode()).decode()}
    stamp=datetime.now().strftime('%Y%m%d-%H%M%S-%f'); rawfile='bulk_latency_'+stamp+'.csv'; summary='bulk_summary_'+stamp+'.csv'
    with open(rawfile,'x',newline='') as rf, open(summary,'x',newline='') as sf:
        rw=csv.writer(rf); sw=csv.writer(sf)
        rw.writerow(['repetition','database','batch','documents','latency_ms']); sw.writerow(['repetition','database','documents','verified_count','duration_seconds','throughput_docs_per_second','mean_batch_ms','sd_batch_ms','p95_batch_ms','p99_batch_ms'])
        for rep in range(1,4):
            for db in (['ArangoDB','CouchDB'] if rep%2 else ['CouchDB','ArangoDB']):
                name='bench_bulk_'+uuid.uuid4().hex[:16]; a=db=='ArangoDB'; created=False
                base=ARANGO_URL+'/_db/'+name if a else COUCH_URL+'/'+name
                try:
                    if a:
                        req(ARANGO_URL+'/_api/database','POST',ah,{'name':name}); created=True
                        req(base+'/_api/collection','POST',ah,{'name':ARANGO_COLLECTION})
                        req(base+'/_api/index?collection='+ARANGO_COLLECTION,'POST',ah,{'type':'persistent','fields':['year','category']})
                    else:
                        req(base,'PUT',ch); created=True
                        req(base+'/_index','POST',ch,{'index':{'fields':['year','category']},'name':'year_category','type':'json'})
                    values=[]; start=time.perf_counter()
                    for i in range(0,len(docs),BATCH_SIZE):
                        batch=docs[i:i+BATCH_SIZE]; t=time.perf_counter()
                        if a:
                            payload=('\n'.join(json.dumps(dict(d,_key=d['id']),ensure_ascii=False) for d in batch)+'\n').encode()
                            result=req(base+'/_api/import?collection='+ARANGO_COLLECTION+'&type=documents&onDuplicate=error','POST',{**ah,'Content-Type':'application/x-ndjson'},raw=payload)
                            if result.get('errors') or result.get('created')!=len(batch): raise RuntimeError(str(result))
                        else:
                            result=req(base+'/_bulk_docs','POST',ch,{'docs':[dict(d,_id=d['id']) for d in batch]})
                            if len(result)!=len(batch) or any('error' in x for x in result): raise RuntimeError('CouchDB bulk failed')
                        values.append((time.perf_counter()-t)*1000)
                    duration=time.perf_counter()-start
                    count=req(base+'/_api/collection/'+ARANGO_COLLECTION+'/count',headers=ah)['count'] if a else len(req(base+'/_all_docs?startkey=%22DOC000001%22&endkey=%22DOC100000%22',headers=ch)['rows'])
                    if count!=len(docs): raise RuntimeError(f'Count mismatch: {count}')
                    for j,v in enumerate(values,1): rw.writerow([rep,db,j,BATCH_SIZE,v])
                    sw.writerow([rep,db,len(docs),count,duration,len(docs)/duration,statistics.mean(values),statistics.stdev(values),pct(values,.95),pct(values,.99)])
                    rf.flush(); sf.flush(); print(f'{db} repetition {rep}/3: {count} verified',flush=True)
                finally:
                    if created:
                        try: req(ARANGO_URL+'/_api/database/'+name if a else base,'DELETE',ah if a else ch)
                        except Exception as e: print(f'Cleanup failed for {name}: {e}')
    print('Saved:',rawfile,summary)
if __name__=='__main__': main()
