
import csv
import json
import os
import time
import requests
import statistics

from benchmark_config import (
    ARANGO_URL,
    ARANGO_DATABASE,
    ARANGO_USER,
    COUCH_URL,
    COUCH_DATABASE,
    COUCH_USER,
    REPETITIONS,
)

YEAR = 2024
CATEGORY = "Machine Learning"
OUTPUT_FILE = "query_results.csv"

session = requests.Session()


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


def couch_auth():
    session.auth = (
        COUCH_USER,
        os.environ["COUCH_PASSWORD"],
    )


def setup_couch_view():
    base = (
        f"{COUCH_URL}/{COUCH_DATABASE}/"
        "_design/benchmark_queries"
    )

    design = {
        "views": {
            "category_by_year": {
                "map": (
                    "function(doc) { "
                    "if (doc.year !== undefined && "
                    "doc.category !== undefined) "
                    "emit([doc.year, doc.category], 1); "
                    "}"
                ),
                "reduce": "_count",
            }
        },
        "language": "javascript",
    }

    old = session.get(base, timeout=30)

    if old.status_code == 200:
        design["_rev"] = old.json()["_rev"]
    elif old.status_code != 404:
        old.raise_for_status()

    response = session.put(
        base,
        json=design,
        timeout=30,
    )
    response.raise_for_status()

    print("CouchDB MapReduce View siap.")


def run_arango(token, operation):
    headers = {
        "Authorization": f"Bearer {token}"
    }

    if operation == "FILTER":
        query = """
        FOR doc IN academic_documents
            FILTER doc.year == @year
                AND doc.category == @category
            COLLECT WITH COUNT INTO total
            RETURN total
        """

        bind_vars = {
            "year": YEAR,
            "category": CATEGORY,
        }

    else:
        query = """
        FOR doc IN academic_documents
            FILTER doc.year == @year
            COLLECT category = doc.category
                WITH COUNT INTO total
            SORT category
            RETURN {
                category: category,
                total: total
            }
        """

        bind_vars = {
            "year": YEAR
        }

    start = time.perf_counter()

    response = requests.post(
        f"{ARANGO_URL}/_db/{ARANGO_DATABASE}/_api/cursor",
        headers=headers,
        json={
            "query": query,
            "bindVars": bind_vars,
        },
        timeout=120,
    )

    response.raise_for_status()

    result = response.json()["result"]

    elapsed = (
        time.perf_counter() - start
    ) * 1000

    return elapsed, result


def run_couch(operation):
    base = (
        f"{COUCH_URL}/{COUCH_DATABASE}/"
        "_design/benchmark_queries/"
        "_view/category_by_year"
    )

    if operation == "FILTER":
        params = {
            "key": json.dumps([YEAR, CATEGORY]),
            "reduce": "true",
        }

    else:
        params = {
            "startkey": json.dumps([YEAR]),
            "endkey": json.dumps([YEAR, {}]),
            "group": "true",
            "group_level": "2",
        }

    start = time.perf_counter()

    response = session.get(
        base,
        params=params,
        timeout=120,
    )

    response.raise_for_status()

    result = response.json()["rows"]

    elapsed = (
        time.perf_counter() - start
    ) * 1000

    return elapsed, result


def get_result_count(database, operation, data):
    if operation == "FILTER":
        if database == "ArangoDB":
            return int(data[0])

        return (
            int(data[0]["value"])
            if data else 0
        )

    if database == "ArangoDB":
        return sum(
            item["total"] for item in data
        )

    return sum(
        int(item["value"]) for item in data
    )


def main():
    print("Menghubungkan ke database...")

    token = arango_token()
    couch_auth()

    check = session.get(
        f"{COUCH_URL}/{COUCH_DATABASE}",
        timeout=30,
    )
    check.raise_for_status()

    setup_couch_view()

    print(
        "Pemanasan query "
        "(tidak dihitung dalam benchmark)..."
    )

    for operation in ["FILTER", "AGGREGATION"]:
        _, arango_data = run_arango(
            token, operation
        )

        _, couch_data = run_couch(operation)

        arango_count = get_result_count(
            "ArangoDB", operation, arango_data
        )

        couch_count = get_result_count(
            "CouchDB", operation, couch_data
        )

        print(
            f"{operation}: "
            f"ArangoDB={arango_count}, "
            f"CouchDB={couch_count}"
        )

        if arango_count != couch_count:
            raise RuntimeError(
                f"Hasil {operation} berbeda "
                "antara kedua database!"
            )

    print(
        "Pemanasan selesai. "
        "Hasil kedua database cocok."
    )

    print("Koneksi berhasil.")
    print(
        f"Filter: tahun {YEAR}, "
        f"kategori {CATEGORY}"
    )
    print(
        f"Jumlah pengulangan: {REPETITIONS}"
    )

    confirmation = input(
        "\nKetik QUERY untuk memulai pengujian: "
    )

    if confirmation.strip().upper() != "QUERY":
        print("Pengujian dibatalkan.")
        return

    results = []

    for operation in ["FILTER", "AGGREGATION"]:
        print(
            f"\n========== {operation} =========="
        )

        for repetition in range(
            1, REPETITIONS + 1
        ):
            order = (
                ["ArangoDB", "CouchDB"]
                if repetition % 2 == 1
                else ["CouchDB", "ArangoDB"]
            )

            for database in order:
                if database == "ArangoDB":
                    elapsed, data = run_arango(
                        token, operation
                    )
                else:
                    elapsed, data = run_couch(
                        operation
                    )

                count = get_result_count(
                    database, operation, data
                )

                results.append({
                    "operation": operation,
                    "repetition": repetition,
                    "database": database,
                    "latency_ms": round(
                        elapsed, 4
                    ),
                    "result_count": count,
                })

                print(
                    f"{database}: "
                    f"{elapsed:.4f} ms | "
                    f"Jumlah hasil: {count}"
                )

    with open(
        OUTPUT_FILE,
        "w",
        newline="",
        encoding="utf-8",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "operation",
                "repetition",
                "database",
                "latency_ms",
                "result_count",
            ],
        )

        writer.writeheader()
        writer.writerows(results)

    print("\n========== RINGKASAN ==========")

    for operation in [
        "FILTER",
        "AGGREGATION",
    ]:
        for database in [
            "ArangoDB",
            "CouchDB",
        ]:
            values = [
                row["latency_ms"]
                for row in results
                if row["operation"] == operation
                and row["database"] == database
            ]

            print(
                f"{operation} - {database}: "
                f"Rata-rata "
                f"{statistics.mean(values):.4f} ms | "
                f"SD "
                f"{statistics.stdev(values):.4f} ms"
            )

    print(
        f"\nHasil tersimpan di {OUTPUT_FILE}"
    )


if __name__ == "__main__":
    main()
