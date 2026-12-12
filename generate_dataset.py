import json
import random
import hashlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

TOTAL = 100_000
SEED = 20261212
OUTPUT = Path("academic_dataset.jsonl")

rng = random.Random(SEED)

topics = {
    "Artificial Intelligence": ["AI", "intelligent systems", "automation", "neural networks"],
    "Machine Learning": ["machine learning", "classification", "prediction", "model evaluation"],
    "Data Science": ["data analytics", "data mining", "statistics", "data processing"],
    "Information Systems": ["information systems", "digital transformation", "user adoption", "technology"],
    "Computer Vision": ["image processing", "object detection", "visual recognition", "deep learning"],
    "Natural Language Processing": ["NLP", "text analysis", "language models", "text classification"],
    "Cybersecurity": ["cybersecurity", "network security", "threat detection", "data protection"],
    "Database Systems": ["database", "NoSQL", "data management", "query processing"]
}

title_templates = [
    "A Study of {topic} for Modern Information Systems",
    "An Evaluation of {topic} Methods and Applications",
    "Improving Data Processing Through {topic}",
    "A Comparative Analysis of {topic} Approaches",
    "The Role of {topic} in Digital Transformation",
    "Performance Assessment of {topic} in Practical Applications",
    "Design and Implementation of {topic} Solutions",
    "Challenges and Opportunities in {topic}"
]

abstract_templates = [
    "This study investigates {keywords} in modern computing environments. "
    "The research evaluates system performance, implementation challenges, "
    "and potential applications using a structured experimental approach.",

    "This research examines the application of {keywords}. "
    "The analysis focuses on effectiveness, reliability, scalability, "
    "and the implications of the proposed approach for information technology.",

    "The paper presents an evaluation of {keywords}. "
    "Experimental observations are used to discuss performance, data management, "
    "and opportunities for further development."
]

author_pool = [
    "A. Pratama", "B. Simanjuntak", "C. Wijaya", "D. Siregar",
    "E. Putri", "F. Santoso", "G. Hutabarat", "H. Lestari",
    "I. Saputra", "J. Manurung", "K. Tampubolon", "L. Nainggolan",
    "M. Sitorus", "N. Situmorang", "O. Pasaribu", "P. Sinaga"
]

institutions = [f"Synthetic Institution {i:02d}" for i in range(1, 21)]

def make_timestamp(year):
    start = datetime(year, 1, 1, tzinfo=timezone.utc)
    days = rng.randint(0, 364)
    seconds = rng.randint(0, 86399)
    value = start + timedelta(days=days, seconds=seconds)
    return value.isoformat().replace("+00:00", "Z")

digest = hashlib.sha256()

with OUTPUT.open("w", encoding="utf-8", newline="\n") as file:
    for i in range(1, TOTAL + 1):
        category = rng.choice(list(topics.keys()))
        keywords = rng.sample(topics[category], k=3)
        year = rng.randint(2020, 2026)

        title = rng.choice(title_templates).format(topic=category)
        title = f"{title}: Study {i:06d}"

        abstract = rng.choice(abstract_templates).format(
            keywords=", ".join(keywords)
        )

        authors = rng.sample(author_pool, k=rng.randint(1, 4))
        created_at = make_timestamp(year)

        created_date = datetime.fromisoformat(
            created_at.replace("Z", "+00:00")
        )
        updated_at = (
            created_date + timedelta(days=rng.randint(1, 90))
        ).isoformat().replace("+00:00", "Z")

        document = {
            "id": f"DOC{i:06d}",
            "title": title,
            "abstract": abstract,
            "authors": authors,
            "year": year,
            "category": category,
            "keywords": keywords,
            "institution": rng.choice(institutions),
            "language": rng.choice(["English", "Indonesian"]),
            "citation_count": rng.randint(0, 500),
            "created_at": created_at,
            "updated_at": updated_at
        }

        line = json.dumps(
            document,
            ensure_ascii=False,
            separators=(",", ":")
        ) + "\n"

        file.write(line)
        digest.update(line.encode("utf-8"))

manifest = {
    "dataset": OUTPUT.name,
    "records": TOTAL,
    "format": "JSON Lines (JSONL)",
    "seed": SEED,
    "synthetic_data": True,
    "sha256": digest.hexdigest()
}

Path("dataset_manifest.json").write_text(
    json.dumps(manifest, indent=2),
    encoding="utf-8"
)

print("DATASET BERHASIL DIBUAT")
print(f"Jumlah dokumen : {TOTAL:,}")
print(f"File           : {OUTPUT.resolve()}")
print(f"SHA-256        : {digest.hexdigest()}")
