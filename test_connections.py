import os
import json
import base64
import urllib.request

def request(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    with urllib.request.urlopen(req, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))

# Test ArangoDB
auth = request(
    "http://localhost:8529/_open/auth",
    data=json.dumps({
        "username": "root",
        "password": os.environ["ARANGO_PASSWORD"]
    }).encode(),
    headers={"Content-Type": "application/json"}
)
token = auth["jwt"]

arango = request(
    "http://localhost:8529/_db/benchmark_db/_api/database/current",
    headers={"Authorization": f"Bearer {token}"}
)
print("ArangoDB: BERHASIL")
print("Database:", arango["result"]["name"])

# Test CouchDB
credentials = base64.b64encode(
    f'admin:{os.environ["COUCH_PASSWORD"]}'.encode()
).decode()

couch = request(
    "http://localhost:5984/_session",
    headers={"Authorization": f"Basic {credentials}"}
)
print("CouchDB: BERHASIL")
print("User:", couch["userCtx"]["name"])
