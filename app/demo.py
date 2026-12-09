import argparse
from pathlib import Path

import pymupdf as fitz


DEMO_DOCUMENTS = {
    "synthetic_application.pdf": [
        "SYNTHETIC DEMO DOCUMENT - NOT AN OFFICIAL SUBMISSION",
        "Application for Extension of Approval",
        "Application ID: SYN-APP-2026-001",
        "Institution ID: SYN-EDU-001",
        "Academic Year: 2026-27",
        "Faculty Count: 24",
    ],
    "synthetic_faculty_statement.pdf": [
        "SYNTHETIC DEMO DOCUMENT - NOT AN OFFICIAL SUBMISSION",
        "Faculty Statement",
        "Application ID: SYN-APP-2026-001",
        "Institution ID: SYN-EDU-001",
        "Academic Year: 2026-27",
        "Faculty Count: 23",
    ],
    "synthetic_infrastructure_statement.pdf": [
        "SYNTHETIC DEMO DOCUMENT - NOT AN OFFICIAL SUBMISSION",
        "Infrastructure Statement",
        "Application ID: SYN-APP-2026-001",
        "Institution ID: SYN-EDU-001",
        "Academic Year: 2026-27",
    ],
}


def write_demo_documents(output_dir: Path) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    created = []
    for filename, lines in DEMO_DOCUMENTS.items():
        document = fitz.open()
        page = document.new_page()
        for index, line in enumerate(lines):
            page.insert_text((72, 72 + index * 24), line, fontsize=11)
        path = output_dir / filename
        document.save(path)
        document.close()
        created.append(path)
    return created


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic AuditLens demo PDFs.")
    parser.add_argument("--output", type=Path, default=Path("demo-data"))
    args = parser.parse_args()
    for path in write_demo_documents(args.output):
        print(path)


if __name__ == "__main__":
    main()
