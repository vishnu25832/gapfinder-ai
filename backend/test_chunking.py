
from ingestion import process_document

file_path = "../storage/uploads/student_1/"

import glob

pdf_files = glob.glob(file_path + "*.pdf")

if not pdf_files:
    print("No uploaded PDF found.")
    raise SystemExit(1)

chunks = process_document(
    pdf_files[0],
    "GapFinder_DBMS_Sample_Study_Material.pdf",
    "notes"
)

print("Total chunks:", len(chunks))

for index, chunk in enumerate(chunks):

    print("\n" + "=" * 60)
    print("Chunk:", index + 1)
    print("Page:", chunk["metadata"]["page"])
    print("Length:", len(chunk["text"]))
    print("Content:", chunk["text"])
