import os
import json
import base64
import urllib.request

def get_json(url, headers):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))

# ArangoDB authentication
auth_data = json.dumps({
    "username": "root",
    "password": os.environ["ARANGO_PASSWORD"]
}).encode()

req = urllib.request.Request(
    "http://localhost:8529/_open/auth",
    data=auth_data,
    headers={"Content-Type": "application/json"}
)
with urllib.request.urlopen(req, timeout=20) as response:
    token = json.loads(response.read().decode())["jwt"]

arango_headers = {"Authorization": f"Bearer {token}"}

arango = get_json(
    "http://localhost:8529/_db/benchmark_db/_api/collection/academic_documents/count",
    arango_headers
)

# CouchDB authentication
credentials = base64.b64encode(
    f'admin:{os.environ["COUCH_PASSWORD"]}'.encode()
).decode()

couch_headers = {"Authorization": f"Basic {credentials}"}

couch = get_json(
    "http://localhost:5984/benchmark_db",
    couch_headers
)

print("ARANGODB")
print("Jumlah dokumen:", arango["count"])
print()
print("COUCHDB")
print("Jumlah dokumen:", couch["doc_count"])
