
import csv
import os
import time
import statistics
import requests

from benchmark_config import (
    ARANGO_URL,
    ARANGO_DATABASE,
    ARANGO_USER,
    COUCH_URL,
    COUCH_DATABASE,
    COUCH_USER,
    REPETITIONS,
)

TOTAL_DOCUMENTS = 1000
FIRST_ID = 1
LAST_ID = FIRST_ID + TOTAL_DOCUMENTS - 1

MARKER_FIELD = "benchmark_update_marker"
OUTPUT_FILE = "update_results_fair.csv"
ARANGO_COLLECTION = "academic_documents"

arango_session = requests.Session()
couch_session = requests.Session()


def document_ids():
    return [
        f"DOC{i:06d}"
        for i in range(FIRST_ID, LAST_ID + 1)
    ]


def arango_token():
    response = requests.post(
        f"{ARANGO_URL}/_open/auth",
        json={
            "username": ARANGO_USER,
            "password": os.environ["ARANGO_PASSWORD"],
        },
        timeout=30,
    )
    response.raise_for_status()
    return response.json()["jwt"]


def setup_connections():
    token = arango_token()

    arango_session.headers.update({
        "Authorization": f"Bearer {token}"
    })

    couch_session.auth = (
        COUCH_USER,
        os.environ["COUCH_PASSWORD"],
    )

    response = couch_session.get(
        f"{COUCH_URL}/{COUCH_DATABASE}",
        timeout=30,
    )
    response.raise_for_status()

    return token


def arango_get_documents(token, keys):
    query = """
    FOR key IN @keys
        FOR doc IN academic_documents
            FILTER doc._key == key
            RETURN doc
    """

    response = arango_session.post(
        f"{ARANGO_URL}/_db/{ARANGO_DATABASE}/_api/cursor",
        json={
            "query": query,
            "bindVars": {"keys": keys},
        },
        timeout=120,
    )
    response.raise_for_status()

    documents = response.json()["result"]

    if len(documents) != TOTAL_DOCUMENTS:
        raise RuntimeError(
            f"Jumlah dokumen ArangoDB salah: {len(documents)}"
        )

    return documents


def couch_get_documents():
    response = couch_session.get(
        f"{COUCH_URL}/{COUCH_DATABASE}/_all_docs",
        params={
            "include_docs": "true",
            "startkey": '"DOC000001"',
            "endkey": '"DOC001000"',
        },
        timeout=120,
    )
    response.raise_for_status()

    documents = [
        row["doc"]
        for row in response.json()["rows"]
    ]

    if len(documents) != TOTAL_DOCUMENTS:
        raise RuntimeError(
            f"Jumlah dokumen CouchDB salah: {len(documents)}"
        )

    return documents


def arango_reset(token, keys):
    query = """
    FOR key IN @keys
        UPDATE key
        WITH { benchmark_update_marker: 0 }
        IN academic_documents
        RETURN NEW._key
    """

    response = arango_session.post(
        f"{ARANGO_URL}/_db/{ARANGO_DATABASE}/_api/cursor",
        json={
            "query": query,
            "bindVars": {"keys": keys},
        },
        timeout=120,
    )
    response.raise_for_status()

    updated = response.json()["result"]

    if len(updated) != TOTAL_DOCUMENTS:
        raise RuntimeError(
            "Jumlah dokumen ArangoDB yang di-reset tidak sesuai."
        )


def couch_reset():
    documents = couch_get_documents()

    for doc in documents:
        doc[MARKER_FIELD] = 0

    response = couch_session.post(
        f"{COUCH_URL}/{COUCH_DATABASE}/_bulk_docs",
        json={"docs": documents},
        timeout=120,
    )
    response.raise_for_status()

    results = response.json()

    errors = [
        item for item in results
        if item.get("error")
    ]

    if errors:
        raise RuntimeError(
            f"Gagal reset CouchDB: {errors[:3]}"
        )

    if len(results) != TOTAL_DOCUMENTS:
        raise RuntimeError(
            "Jumlah dokumen CouchDB yang di-reset tidak sesuai."
        )


def update_arango_document(doc, repetition):
    doc_id = doc["_key"]

    # Siapkan seluruh isi dokumen untuk replacement.
    payload = {
        key: value
        for key, value in doc.items()
        if key not in ("_id", "_key", "_rev")
    }

    # Ubah marker sesuai nomor pengulangan.
    payload[MARKER_FIELD] = repetition

    start = time.perf_counter()

    response = arango_session.put(
        f"{ARANGO_URL}/_db/{ARANGO_DATABASE}/_api/document/"
        f"{ARANGO_COLLECTION}/{doc_id}",
        json=payload,
        timeout=30,
    )

    response.raise_for_status()

    elapsed = (
        time.perf_counter() - start
    ) * 1000

    return elapsed


def update_couch_document(doc, repetition):
    doc_id = doc["_id"]

    # Ubah marker sesuai nomor pengulangan.
    doc[MARKER_FIELD] = repetition

    start = time.perf_counter()

    response = couch_session.put(
        f"{COUCH_URL}/{COUCH_DATABASE}/{doc_id}",
        json=doc,
        timeout=30,
    )

    response.raise_for_status()

    data = response.json()

    if not data.get("ok"):
        raise RuntimeError(
            f"Gagal update {doc_id}: {data}"
        )

    # Simpan revision terbaru untuk update berikutnya.
    doc["_rev"] = data["rev"]

    elapsed = (
        time.perf_counter() - start
    ) * 1000

    return elapsed


def percentile(values, percent):
    ordered = sorted(values)

    index = int(
        (percent / 100) * len(ordered) + 0.999999
    ) - 1

    index = max(0, min(index, len(ordered) - 1))

    return ordered[index]


def save_results(results):
    with open(
        OUTPUT_FILE,
        "w",
        newline="",
        encoding="utf-8",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "repetition",
                "database",
                "document_id",
                "latency_ms",
            ],
        )

        writer.writeheader()
        writer.writerows(results)


def main():
    print("Menghubungkan ke database...")

    token = setup_connections()
    keys = document_ids()

    print("Koneksi ArangoDB dan CouchDB berhasil.")
    print(f"Jumlah dokumen: {TOTAL_DOCUMENTS}")
    print(f"Pengulangan: {REPETITIONS}")
    print("Metode: Full-document replacement (PUT)")
    print("Marker: berubah sesuai nomor pengulangan (1, 2, 3)")
    print(f"File hasil: {OUTPUT_FILE}")

    confirmation = input(
        "\nKetik UPDATE untuk memulai benchmark: "
    )

    if confirmation.strip().upper() != "UPDATE":
        print("Pengujian dibatalkan.")
        return

    results = []

    try:
        for repetition in range(1, REPETITIONS + 1):
            print(
                f"\n========== PENGULANGAN {repetition} =========="
            )

            # Reset dilakukan di luar waktu pengukuran.
            arango_reset(token, keys)
            couch_reset()

            # Ambil dokumen lengkap sebelum pengukuran.
            arango_documents = arango_get_documents(
                token, keys
            )
            couch_documents = couch_get_documents()

            order = (
                ["ArangoDB", "CouchDB"]
                if repetition % 2 == 1
                else ["CouchDB", "ArangoDB"]
            )

            for database in order:
                print(f"\n{database}: memulai update...")

                latencies = []
                batch_start = time.perf_counter()

                if database == "ArangoDB":
                    for doc in arango_documents:
                        elapsed = update_arango_document(
                            doc, repetition
                        )

                        latencies.append(elapsed)

                        results.append({
                            "repetition": repetition,
                            "database": database,
                            "document_id": doc["_key"],
                            "latency_ms": round(elapsed, 4),
                        })

                else:
                    for doc in couch_documents:
                        elapsed = update_couch_document(
                            doc, repetition
                        )

                        latencies.append(elapsed)

                        results.append({
                            "repetition": repetition,
                            "database": database,
                            "document_id": doc["_id"],
                            "latency_ms": round(elapsed, 4),
                        })

                total_seconds = (
                    time.perf_counter() - batch_start
                )

                throughput = (
                    TOTAL_DOCUMENTS / total_seconds
                )

                print(
                    f"Dokumen berhasil dikirim: {len(latencies)}"
                )
                print(
                    f"Rata-rata latensi: "
                    f"{statistics.mean(latencies):.4f} ms"
                )
                print(
                    f"P95: {percentile(latencies, 95):.4f} ms"
                )
                print(
                    f"P99: {percentile(latencies, 99):.4f} ms"
                )
                print(
                    f"Throughput: {throughput:.2f} dokumen/detik"
                )

            # Simpan progres setelah setiap pengulangan.
            save_results(results)

        print("\n========== RINGKASAN UPDATE ==========")

        for database in ["ArangoDB", "CouchDB"]:
            repetition_means = []

            for repetition in range(1, REPETITIONS + 1):
                values = [
                    row["latency_ms"]
                    for row in results
                    if row["database"] == database
                    and row["repetition"] == repetition
                ]

                repetition_means.append(
                    statistics.mean(values)
                )

                print(
                    f"{database} - Pengulangan {repetition}: "
                    f"{statistics.mean(values):.4f} ms"
                )

            print(
                f"{database} - Rata-rata keseluruhan: "
                f"{statistics.mean(repetition_means):.4f} ms"
            )

            print(
                f"{database} - SD antar-pengulangan: "
                f"{statistics.stdev(repetition_means):.4f} ms"
            )

        print(f"\nData tersimpan di {OUTPUT_FILE}")

    finally:
        print(
            "\nMengembalikan marker ke nilai awal (0)..."
        )
        arango_reset(token, keys)
        couch_reset()
        print("Pemulihan marker selesai.")


if __name__ == "__main__":
    main()
