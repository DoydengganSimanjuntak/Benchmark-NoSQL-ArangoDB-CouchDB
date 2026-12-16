import csv
import math
import statistics
from datetime import datetime
import query_benchmark as q

SAMPLES = 100
EXPECTED = {'FILTER': 1818, 'AGGREGATION': 14519}

def main():
    token = q.arango_token()
    q.couch_auth()
    def measure(db, op):
        elapsed, data = q.run_arango(token, op) if db == 'ArangoDB' else q.run_couch(op)
        count = q.get_result_count(db, op, data)
        if count != EXPECTED[op]:
            raise RuntimeError(f'{db} {op}: expected {EXPECTED[op]}, got {count}')
        return elapsed, count
    # Reuse existing view; do not rewrite design documents.
    for op in EXPECTED:
        for db in ('ArangoDB', 'CouchDB'):
            measure(db, op)
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    raw = f'query_latency_{stamp}.csv'
    summary = f'query_summary_{stamp}.csv'
    rows = []
    with open(raw, 'x', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['operation','repetition','sample','database','latency_ms','result_count'])
        for op in EXPECTED:
            for rep in range(1,4):
                for sample in range(1,SAMPLES+1):
                    order = ('ArangoDB','CouchDB') if (rep+sample)%2 == 0 else ('CouchDB','ArangoDB')
                    for db in order:
                        elapsed, count = measure(db, op)
                        w.writerow([op,rep,sample,db,elapsed,count])
                        rows.append((op,rep,db,elapsed))
                f.flush()
                print(f'{op}: repetition {rep}/3 complete', flush=True)
    with open(summary,'x',newline='',encoding='utf-8') as f:
        w=csv.writer(f)
        w.writerow(['operation','repetition','database','samples','mean_ms','sd_ms','p95_ms','p99_ms','throughput_queries_per_second'])
        for op in EXPECTED:
            for rep in range(1,4):
                for db in ('ArangoDB','CouchDB'):
                    v=sorted(r[3] for r in rows if r[:3]==(op,rep,db))
                    w.writerow([op,rep,db,len(v),statistics.mean(v),statistics.stdev(v),v[math.ceil(.95*len(v))-1],v[math.ceil(.99*len(v))-1],1000*len(v)/sum(v)])
    print('Saved:',raw,summary)

if __name__ == '__main__':
    main()
