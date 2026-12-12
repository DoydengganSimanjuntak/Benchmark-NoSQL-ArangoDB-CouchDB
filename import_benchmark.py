import os
import json
import csv
import base64
import time
import math
import statistics
import urllib.request
import urllib.parse
from benchmark_config import (
    ARANGO_URL, ARANGO_DATABASE, ARANGO_COLLECTION,
    COUCH_URL, COUCH_DATABASE, DATASET_FILE,
    BATCH_SIZE, REPETITIONS
)

EXPECTED_DOCUMENTS = 100000
TIMEOUT = 180


def request_json(url, method="GET", headers=None, body=None):
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")

    req = urllib.request.Request(
        url, data=data, headers=headers or {}, method=method
    )

    with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
        raw = response.read().decode("utf-8")
        return json.loads(raw) if raw else {}


def get_arango_token():
    body = {
        "username": "root",
        "password": os.environ["ARANGO_PASSWORD"]
    }
    result = request_json(
        f"{ARANGO_URL}/_open/auth",
        method="POST",
        headers={"Content-Type": "application/json"},
        body=body
    )
    return {"Authorization": f"Bearer {result['jwt']}"}


def get_couch_headers():
    credentials = base64.b64encode(
        f"admin:{os.environ['COUCH_PASSWORD']}".encode()
    ).decode()
    return {
        "Authorization": f"Basic {credentials}",
        "Content-Type": "application/json"
    }


def read_batches():
    batch = []
    total = 0

    with open(DATASET_FILE, "r", encoding="utf-8") as file:
        for line in file:
            document = json.loads(line)
            batch.append(document)
            total += 1

            if len(batch) >= BATCH_SIZE:
                yield batch
                batch = []

    if batch:
        yield batch

    if total != EXPECTED_DOCUMENTS:
        raise ValueError(
            f"Dataset berisi {total} dokumen, seharusnya "
            f"{EXPECTED_DOCUMENTS}."
        )


def reset_arango(headers):
    url = (
        f"{ARANGO_URL}/_db/{ARANGO_DATABASE}"
        f"/_api/collection/{ARANGO_COLLECTION}/truncate"
    )
    request_json(url, method="PUT", headers=headers)


def count_arango(headers):
    url = (
        f"{ARANGO_URL}/_db/{ARANGO_DATABASE}"
        f"/_api/collection/{ARANGO_COLLECTION}/count"
    )
    return request_json(url, headers=headers)["count"]


def reset_couch(headers):
    # Hapus hanya dokumen dataset DOC..., pertahankan dokumen indeks _design.
    start_key = "DOC000001"
    end_key = "DOC100000"

    while True:
        params = urllib.parse.urlencode({
            "startkey": json.dumps(start_key),
            "endkey": json.dumps(end_key),
            "include_docs": "true",
            "limit": BATCH_SIZE
        })

        url = f"{COUCH_URL}/{COUCH_DATABASE}/_all_docs?{params}"
        result = request_json(url, headers=headers)
        rows = result.get("rows", [])

        if not rows:
            break

        deletions = [
            {
                "_id": row["id"],
                "_rev": row["doc"]["_rev"],
                "_deleted": True
            }
            for row in rows
            if row["id"].startswith("DOC") and "doc" in row
        ]

        if deletions:
            response = request_json(
                f"{COUCH_URL}/{COUCH_DATABASE}/_bulk_docs",
                method="POST",
                headers=headers,
                body={"docs": deletions}
            )
            failures = [item for item in response if "error" in item]
            if failures:
                raise RuntimeError(
                    f"Gagal menghapus dokumen CouchDB: {failures[:3]}"
                )

        if len(rows) < BATCH_SIZE:
            break

        # Mulai setelah ID terakhir agar tidak membaca halaman yang sama.
        start_key = rows[-1]["id"] + "\u0000"


def count_couch(headers):
    params = urllib.parse.urlencode({
        "startkey": json.dumps("DOC000001"),
        "endkey": json.dumps("DOC100000"),
        "limit": EXPECTED_DOCUMENTS + 1
    })
    url = f"{COUCH_URL}/{COUCH_DATABASE}/_all_docs?{params}"
    result = request_json(url, headers=headers)
    return len(result["rows"])


def insert_arango(headers):
    started = time.perf_counter()
    total = 0

    for batch in read_batches():
        lines = []
        for document in batch:
            item = dict(document)
            item["_key"] = item["id"]
            lines.append(json.dumps(item, ensure_ascii=False))

        payload = ("\n".join(lines) + "\n").encode("utf-8")
        url = (
            f"{ARANGO_URL}/_db/{ARANGO_DATABASE}/_api/import"
            f"?collection={ARANGO_COLLECTION}&type=documents"
            f"&onDuplicate=error"
        )

        req = urllib.request.Request(
            url,
            data=payload,
            headers={
                **headers,
                "Content-Type": "application/x-ndjson"
            },
            method="POST"
        )

        with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
            result = json.loads(response.read().decode("utf-8"))

        if result.get("errors", 0) > 0:
            raise RuntimeError(f"ArangoDB import error: {result}")

        total += len(batch)

    duration = time.perf_counter() - started
    return duration, total


def insert_couch(headers):
    started = time.perf_counter()
    total = 0

    for batch in read_batches():
        documents = []
        for document in batch:
            item = dict(document)
            item["_id"] = item["id"]
            documents.append(item)

        result = request_json(
            f"{COUCH_URL}/{COUCH_DATABASE}/_bulk_docs",
            method="POST",
            headers=headers,
            body={"docs": documents}
        )

        failures = [item for item in result if "error" in item]
        if failures:
            raise RuntimeError(
                f"CouchDB import error: {failures[:3]}"
            )

        total += len(batch)

    duration = time.perf_counter() - started
    return duration, total


def main():
    if not os.path.exists(DATASET_FILE):
        raise FileNotFoundError(f"Dataset tidak ditemukan: {DATASET_FILE}")

    if not os.environ.get("ARANGO_PASSWORD"):
        raise RuntimeError("ARANGO_PASSWORD belum tersedia.")
    if not os.environ.get("COUCH_PASSWORD"):
        raise RuntimeError("COUCH_PASSWORD belum tersedia.")

    print("Menghubungkan ke database...")
    arango_headers = get_arango_token()
    couch_headers = get_couch_headers()

    print("Koneksi berhasil.")
    print(f"Target: {EXPECTED_DOCUMENTS:,} dokumen")
    print(f"Batch: {BATCH_SIZE}")
    print(f"Pengulangan: {REPETITIONS}")

    confirmation = input(
        "\nKetik IMPORT untuk memulai pengujian: "
    ).strip()

    if confirmation != "IMPORT":
        print("Pengujian dibatalkan.")
        return

    results = []

    for repetition in range(1, REPETITIONS + 1):
        print(f"\n========== PENGULANGAN {repetition} ==========")

        # Urutan bergantian untuk mengurangi bias urutan pengujian.
        order = (
            ["ArangoDB", "CouchDB"]
            if repetition % 2 == 1
            else ["CouchDB", "ArangoDB"]
        )

        for database in order:
            print(f"\nMenyiapkan {database}...")
            if database == "ArangoDB":
                reset_arango(arango_headers)
            else:
                reset_couch(couch_headers)

            print(f"Memulai import {database}...")
            if database == "ArangoDB":
                duration, inserted = insert_arango(arango_headers)
                actual_count = count_arango(arango_headers)
            else:
                duration, inserted = insert_couch(couch_headers)
                actual_count = count_couch(couch_headers)

            if inserted != EXPECTED_DOCUMENTS:
                raise RuntimeError(
                    f"{database}: jumlah yang dikirim {inserted}, "
                    f"seharusnya {EXPECTED_DOCUMENTS}."
                )

            if actual_count != EXPECTED_DOCUMENTS:
                raise RuntimeError(
                    f"{database}: jumlah dokumen terverifikasi "
                    f"{actual_count}, seharusnya {EXPECTED_DOCUMENTS}."
                )

            throughput = inserted / duration

            row = {
                "repetition": repetition,
                "database": database,
                "documents": inserted,
                "verified_count": actual_count,
                "duration_seconds": round(duration, 6),
                "throughput_docs_per_second": round(throughput, 2)
            }
            results.append(row)

            print(f"Dokumen terverifikasi: {actual_count:,}")
            print(f"Durasi: {duration:.3f} detik")
            print(f"Throughput: {throughput:,.2f} dokumen/detik")

    with open("import_results.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)

    print("\n========== RINGKASAN ==========")

    for database in ["ArangoDB", "CouchDB"]:
        durations = [
            row["duration_seconds"]
            for row in results if row["database"] == database
        ]
        throughputs = [
            row["throughput_docs_per_second"]
            for row in results if row["database"] == database
        ]

        print(f"\n{database}")
        print(f"Rata-rata durasi: {statistics.mean(durations):.3f} detik")
        print(
            "SD durasi: "
            f"{statistics.stdev(durations):.3f} detik"
        )
        print(
            "Rata-rata throughput: "
            f"{statistics.mean(throughputs):,.2f} dokumen/detik"
        )

    print("\nHasil tersimpan di import_results.csv")


if __name__ == "__main__":
    main()
