"""Index the files in /sample_docs. Run from the backend folder: python -m scripts.seed_samples"""

import hashlib

from app.config import SAMPLE_DOCS_DIR, get_settings
from app.container import Container, build_container

SAMPLE_DEPARTMENTS = {
    "IT_Security_Policy.pdf": "IT",
    "HR_Leave_and_Remote_Work_SOP.docx": "HR",
    "Vendor_Procurement_Guidelines.pdf": "Procurement",
    "API_Integration_Handbook.md": "Engineering",
    "Travel_and_Expense_Policy.txt": "Finance",
}


def seed_samples(container: Container) -> None:
    for filename, department in SAMPLE_DEPARTMENTS.items():
        path = SAMPLE_DOCS_DIR / filename
        existing = container.documents.find_by_hash(hashlib.sha256(path.read_bytes()).hexdigest())
        if existing and existing["status"] == "ready":
            print(f"  already indexed: {filename}")
            continue
        document = container.ingestion.register(path, filename, department)
        container.ingestion.process(path, document)
        document = container.documents.get(str(document["id"]))
        if document["status"] != "ready":
            raise SystemExit(f"Could not index {filename}: {document['error_message']}")
        print(f"  indexed: {filename} ({document['chunk_count']} chunks)")


if __name__ == "__main__":
    container = build_container(get_settings())
    try:
        seed_samples(container)
    finally:
        container.pool.close()
