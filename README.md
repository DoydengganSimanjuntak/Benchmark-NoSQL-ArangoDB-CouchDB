
# Comparative Benchmark of ArangoDB and Apache CouchDB

## 1. Deskripsi Proyek

Proyek ini merupakan penelitian komparatif untuk mengevaluasi kinerja ArangoDB dan Apache CouchDB dalam mengelola data dokumen akademik sintetis serta meninjau kesesuaiannya untuk kebutuhan sistem kecerdasan buatan (Artificial Intelligence/AI).

Pengujian dilakukan menggunakan dataset sebanyak 100.000 dokumen dengan empat skenario utama:

1. Bulk Insert
2. Read by Key
3. Filtered Query and Aggregation
4. Full-document Update

Setiap skenario benchmark dilakukan sebanyak tiga kali pengulangan.

## 2. Teknologi yang Digunakan

- ArangoDB 3.12.14 Enterprise
- Apache CouchDB 3.5.3
- Docker Desktop dengan backend WSL2
- Python 3.13.2
- Python Requests
- Windows 10

## 3. Dataset

Dataset yang digunakan adalah dataset sintetis dokumen akademik, bukan kumpulan artikel ilmiah nyata.

Informasi dataset:

- Jumlah dokumen: 100.000
- Format: JSON Lines (.jsonl)
- Nama file: academic_dataset.jsonl
- Ukuran: sekitar 64,7 MB
- ID dokumen: DOC000001 sampai DOC100000
- Jumlah atribut: 12

Atribut dokumen meliputi:

- id
- title
- abstract
- authors
- year
- category
- keywords
- institution
- language
- citation_count
- created_at
- updated_at

Hash SHA-256:

`4f6e2d442e88e88d3afa2be11ef5a658f497d5b7ff3ea777d2383328f77cc1e6`

## 4. Struktur Proyek

```text
Benchmark-NoSQL/
├── academic_dataset.jsonl
├── benchmark_config.py
├── check_database.py
├── dataset_manifest.json
├── generate_dataset.py
├── import_benchmark.py
├── import_results.csv
├── query_benchmark.py
├── query_results.csv
├── read_benchmark.py
├── read_results.csv
├── test_connections.py
├── update_benchmark.py
├── update_results_fair.csv
├── .gitignore
└── README.md
```

## 5. Konfigurasi Database

Konfigurasi koneksi berada di `benchmark_config.py`.

ArangoDB:
- URL: http://localhost:8529
- Database: benchmark_db
- Collection: academic_documents
- Username: root

Apache CouchDB:
- URL: http://localhost:5984
- Database: benchmark_db
- Username: admin

Password dibaca melalui environment variable:
- ARANGO_PASSWORD
- COUCH_PASSWORD

Password tidak disimpan secara langsung di dalam repository.

## 6. Persiapan Lingkungan

Pastikan Docker Desktop berjalan dan kedua container database tersedia.

Pasang dependensi Python:

```powershell
python -m pip install requests
```

Pastikan environment variable ARANGO_PASSWORD dan COUCH_PASSWORD sudah diatur sebelum menjalankan skrip benchmark.

## 7. Metodologi Benchmark

Pengujian menggunakan dataset dan lingkungan Docker yang sama untuk kedua database.

Setiap skenario dilakukan sebanyak tiga kali pengulangan.

Skenario pengujian:

1. Bulk Insert: memasukkan 100.000 dokumen ke masing-masing database.
2. Read by Key: membaca 1.000 dokumen berdasarkan ID secara berurutan.
3. Filtered Query: mengambil dokumen berdasarkan tahun dan kategori.
4. Aggregation: menghitung jumlah dokumen berdasarkan kategori untuk tahun 2024.
5. Full-document Update: memperbarui 1.000 dokumen dengan operasi penggantian dokumen secara penuh.

Hasil pengujian disimpan dalam file CSV agar dapat dianalisis dan digunakan kembali.

## 8. Ringkasan Hasil Benchmark

### 8.1 Bulk Insert

| Database | Rata-rata waktu | Rata-rata throughput |
|---|---:|---:|
| ArangoDB | 4,1785 detik | 24.338,86 dokumen/detik |
| CouchDB | 17,0767 detik | 5.948,00 dokumen/detik |

Pada pengujian bulk insert ini, ArangoDB menunjukkan throughput lebih tinggi dibandingkan CouchDB.

### 8.2 Read by Key

| Metrik | ArangoDB | CouchDB |
|---|---:|---:|
| Average latency | 10,3034 ms | 12,8558 ms |
| P95 latency | 24,9400 ms | 27,5814 ms |
| P99 latency | 28,0136 ms | 29,9235 ms |
| Throughput | 97,68 dokumen/detik | 77,82 dokumen/detik |

### 8.3 Filtered Query

Kondisi pengujian: tahun 2024 dan kategori Machine Learning.

| Database | Rata-rata latency |
|---|---:|
| ArangoDB | 17,0450 ms |
| CouchDB | 4,8462 ms |

Kedua database menghasilkan 1.818 dokumen.

### 8.4 Aggregation

Kondisi pengujian: pengelompokan dokumen berdasarkan kategori pada tahun 2024.

| Database | Rata-rata latency |
|---|---:|
| ArangoDB | 23,5129 ms |
| CouchDB | 9,2275 ms |

Kedua database menghasilkan jumlah yang sama, yaitu 14.519 dokumen dalam 8 kategori.

### 8.5 Full-document Update

| Metrik | ArangoDB | CouchDB |
|---|---:|---:|
| Average latency | 45,3513 ms | 51,8045 ms |

Pengujian menggunakan penggantian dokumen secara penuh pada kedua database. Sebanyak 1.000 dokumen diperbarui pada setiap pengulangan.

## 9. Penggunaan Sumber Daya

Pengukuran ukuran direktori data:

| Database | Ukuran direktori data |
|---|---:|
| ArangoDB | 133.044.879 byte |
| CouchDB | 153.467.018 byte |

Snapshot penggunaan memori setelah benchmark:

| Database | Penggunaan RAM |
|---|---:|
| ArangoDB | 350,1 MiB |
| CouchDB | 284,7 MiB |

Pengukuran RAM merupakan snapshot setelah benchmark menggunakan Docker Stats, bukan pengukuran rata-rata atau puncak penggunaan selama proses benchmark.

Ukuran direktori data mencakup data, indeks, dan metadata sistem.

## 10. Keterbatasan Pengujian

Beberapa keterbatasan penelitian ini adalah:

- Dataset yang digunakan merupakan data sintetis.
- Pengujian dilakukan pada satu lingkungan perangkat keras dan perangkat lunak.
- Setiap skenario hanya dilakukan sebanyak tiga pengulangan.
- Pengujian Read by Key menggunakan pembacaan berurutan dan tidak merepresentasikan kondisi cold cache.
- Pola eksekusi query berbeda antara AQL pada ArangoDB dan MapReduce View pada CouchDB.
- P95 dan P99 tidak dicatat untuk Bulk Insert dan Filtered Query/Aggregation.
- Pengukuran RAM hanya berupa snapshot setelah benchmark.
- Hasil benchmark tidak dapat digeneralisasi untuk semua beban kerja dan konfigurasi database.

## 11. Anggota Kelompok

- Doy Denggan Simanjuntak (12S24033)
- Pedro Simangunsong (12S24011)

## Team Contributions

- Doy Denggan Simanjuntak: ArangoDB configuration,
  benchmark execution, and performance analysis.
- Pedro Simangunsong: Apache CouchDB research,
  benchmark methodology, and comparative analysis.
