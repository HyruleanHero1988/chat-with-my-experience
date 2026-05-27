from io import BytesIO
from typing import Iterable

import boto3
from langchain_core.documents import Document
from pypdf import PdfReader


SUPPORTED_EXTENSIONS = (".txt", ".md", ".pdf")


def _read_pdf_bytes(content: bytes) -> str:
    reader = PdfReader(BytesIO(content))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(pages).strip()


def iter_s3_documents(bucket_name: str, prefix: str = "") -> Iterable[Document]:
    if not bucket_name:
        raise ValueError("S3 bucket name is required when data_source=s3")

    s3 = boto3.client("s3")
    paginator = s3.get_paginator("list_objects_v2")

    for page in paginator.paginate(Bucket=bucket_name, Prefix=prefix):
        for item in page.get("Contents", []):
            key = item["Key"]
            if not key.lower().endswith(SUPPORTED_EXTENSIONS):
                continue

            obj = s3.get_object(Bucket=bucket_name, Key=key)
            content = obj["Body"].read()
            if key.lower().endswith(".pdf"):
                text = _read_pdf_bytes(content)
            else:
                text = content.decode("utf-8", errors="ignore")

            if not text.strip():
                continue

            yield Document(
                page_content=text,
                metadata={
                    "source": f"s3://{bucket_name}/{key}",
                    "filename": key.rsplit("/", 1)[-1],
                    "s3_key": key,
                    "loader": "s3",
                },
            )

