import os
import csv
import json
import base64
import time
import statistics
import urllib.request
import urllib.parse
import urllib.error

from benchmark_config import (
    ARANGO_URL, ARANGO_DATABASE, ARANGO_COLLECTION,
    COUCH_URL, COUCH_DATABASE, REPETITIONS
)

DOCUMENTS_PER_TEST = 1000
TIMEOUT = 60


def get_json(url, headers):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8"))


def get_arango_headers():
    body = json.dumps({
        "username": "root",
        "password": os.environ["ARANGO_PASSWORD"]
    }).encode()

    req = urllib.request.Request(
        f"{ARANGO_URL}/_open/auth",
        data=body,
        headers={"Content-Type": "application/json"}
    )

    with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
        token = json.loads(response.read().decode())["jwt"]

    return {"Authorization": f"Bearer {token}"}


def get_couch_headers():
    credentials = base64.b64encode(
        f"admin:{os.environ['COUCH_PASSWORD']}".encode()
    ).decode()

    return {"Authorization": f"Basic {credentials}"}


def percentile(values, percent):
    ordered = sorted(values)
    index = max(0, int(len(ordered) * percent / 100 + 0.999999) - 1)
    return ordered[index]


def read_arango(headers, document_ids):
    latencies = []

    for doc_id in document_ids:
        url = (
            f"{ARANGO_URL}/_db/{ARANGO_DATABASE}"
            f"/_api/document/{ARANGO_COLLECTION}/{doc_id}"
        )

        started = time.perf_counter()
        get_json(url, headers)
        elapsed = (time.perf_counter() - started) * 1000
        latencies.append(elapsed)

    return latencies


def read_couch(headers, document_ids):
    latencies = []

    for doc_id in document_ids:
        encoded_id = urllib.parse.quote(doc_id, safe="")
        url = f"{COUCH_URL}/{COUCH_DATABASE}/{encoded_id}"

        started = time.perf_counter()
        get_json(url, headers)
        elapsed = (time.perf_counter() - started) * 1000
        latencies.append(elapsed)

    return latencies


def main():
    if not os.environ.get("ARANGO_PASSWORD"):
        raise RuntimeError("ARANGO_PASSWORD belum tersedia.")

    if not os.environ.get("COUCH_PASSWORD"):
        raise RuntimeError("COUCH_PASSWORD belum tersedia.")

    document_ids = [
        f"DOC{i:06d}"
        for i in range(1, DOCUMENTS_PER_TEST + 1)
    ]

    print("Menghubungkan ke database...")
    arango_headers = get_arango_headers()
    couch_headers = get_couch_headers()
    print("Koneksi berhasil.")

    print(f"Dokumen per pengulangan: {DOCUMENTS_PER_TEST}")
    print(f"Jumlah pengulangan: {REPETITIONS}")

    confirmation = input(
        "\nKetik READ untuk memulai pengujian: "
    ).strip()

    if confirmation != "READ":
        print("Pengujian dibatalkan.")
        return

    results = []
    all_latencies = {
        "ArangoDB": [],
        "CouchDB": []
    }

    for repetition in range(1, REPETITIONS + 1):
        print(f"\n========== PENGULANGAN {repetition} ==========")

        order = (
            ["ArangoDB", "CouchDB"]
            if repetition % 2 == 1
            else ["CouchDB", "ArangoDB"]
        )

        for database in order:
            print(f"\nMembaca data dari {database}...")

            started = time.perf_counter()

            if database == "ArangoDB":
                latencies = read_arango(
                    arango_headers, document_ids
                )
            else:
                latencies = read_couch(
                    couch_headers, document_ids
                )

            total_duration = time.perf_counter() - started
            all_latencies[database].extend(latencies)

            average = statistics.mean(latencies)
            p95 = percentile(latencies, 95)
            p99 = percentile(latencies, 99)
            throughput = len(latencies) / total_duration

            results.append({
                "repetition": repetition,
                "database": database,
                "documents_read": len(latencies),
                "avg_latency_ms": round(average, 4),
                "p95_latency_ms": round(p95, 4),
                "p99_latency_ms": round(p99, 4),
                "duration_seconds": round(total_duration, 4),
                "throughput_docs_per_second": round(throughput, 2)
            })

            print(f"Dokumen berhasil dibaca: {len(latencies):,}")
            print(f"Rata-rata latency: {average:.4f} ms")
            print(f"P95 latency: {p95:.4f} ms")
            print(f"P99 latency: {p99:.4f} ms")
            print(f"Throughput: {throughput:,.2f} dokumen/detik")

    with open(
        "read_results.csv", "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=results[0].keys()
        )
        writer.writeheader()
        writer.writerows(results)

    print("\n========== RINGKASAN ==========")

    for database, values in all_latencies.items():
        print(f"\n{database}")
        print(f"Rata-rata latency: {statistics.mean(values):.4f} ms")
        print(f"P95 latency: {percentile(values, 95):.4f} ms")
        print(f"P99 latency: {percentile(values, 99):.4f} ms")

    print("\nHasil tersimpan di read_results.csv")


if __name__ == "__main__":
    main()
