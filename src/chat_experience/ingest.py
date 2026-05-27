from __future__ import annotations

from collections import Counter
from hashlib import sha256
from time import perf_counter

from langchain_text_splitters import RecursiveCharacterTextSplitter

from chat_experience.config import settings
from chat_experience.filtering import ContentFilter, DEFAULT_BLOCKED_KEYWORDS
from chat_experience.loaders.local_loader import iter_local_documents
from chat_experience.loaders.s3_loader import iter_s3_documents
from chat_experience.vector_store import get_chroma_store


def _load_documents():
    if settings.data_source == "local":
        return list(iter_local_documents(settings.local_journals_dir))
    return list(iter_s3_documents(bucket_name=settings.s3_bucket_name or "", prefix=settings.s3_prefix))


def _chunk_id(chunk) -> str:
    source = str(chunk.metadata.get("source", "unknown"))
    start_index = str(chunk.metadata.get("start_index", "na"))
    payload = f"{source}|{start_index}|{chunk.page_content}".encode("utf-8", errors="ignore")
    return sha256(payload).hexdigest()


def _flush_batch(store, batch: list) -> int:
    if not batch:
        return 0
    texts = [doc.page_content for doc in batch]
    metadatas = [doc.metadata for doc in batch]
    ids = [_chunk_id(doc) for doc in batch]
    store.add_texts(texts=texts, metadatas=metadatas, ids=ids)
    _persist_store(store)
    return len(batch)


def _persist_store(store) -> None:
    # Newer Chroma persists automatically; older wrappers expose persist().
    persist_fn = getattr(store, "persist", None)
    if callable(persist_fn):
        persist_fn()


def run_ingestion() -> None:
    started = perf_counter()
    print("Starting ingestion...")
    documents = _load_documents()
    if not documents:
        raise RuntimeError("No source documents found for ingestion.")
    print(f"Loaded {len(documents)} source files.")

    content_filter = ContentFilter(
        blocked_keywords=DEFAULT_BLOCKED_KEYWORDS,
        use_llm_filter=settings.enable_llm_filter,
        filter_model=settings.filter_model,
    )

    allowed_chunks = []
    rejection_reasons = Counter()

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        add_start_index=True,
    )
    chunks = splitter.split_documents(documents)
    print(
        f"Created {len(chunks)} chunks "
        f"(size={settings.chunk_size}, overlap={settings.chunk_overlap})."
    )

    store = get_chroma_store()
    if settings.ingestion_reset_collection:
        store.reset_collection()
        print("Collection reset before ingestion.")

    total_chunks = len(chunks)
    embedded_count = 0
    batch: list = []

    for idx, chunk in enumerate(chunks, start=1):
        result = content_filter.filter_document(chunk)
        if result.allowed:
            allowed_chunks.append(chunk)
            batch.append(chunk)
        else:
            rejection_reasons[result.reason] += 1

        if len(batch) >= settings.ingestion_batch_size:
            embedded_count += _flush_batch(store, batch)
            batch = []
            print(
                f"[embed] persisted {embedded_count}/{total_chunks} filtered chunks "
                f"(processed {idx}/{total_chunks} source chunks)"
            )

        if idx % max(settings.ingestion_log_every, 1) == 0:
            elapsed = perf_counter() - started
            print(
                f"[filter] processed {idx}/{total_chunks} chunks | "
                f"allowed={len(allowed_chunks)} rejected={idx - len(allowed_chunks)} "
                f"| elapsed={elapsed:.1f}s"
            )

    print("Ingestion complete.")
    print(f"Total files loaded: {len(documents)}")
    print(f"Total chunks created: {len(chunks)}")
    print(f"Allowed chunks stored: {len(allowed_chunks)}")
    print(f"Rejected chunks: {len(chunks) - len(allowed_chunks)}")
    if rejection_reasons:
        print("Rejection reason counts:")
        for reason, count in rejection_reasons.items():
            print(f" - {reason}: {count}")

    if batch:
        embedded_count += _flush_batch(store, batch)
        print(
            f"[embed] persisted {embedded_count}/{total_chunks} filtered chunks "
            f"(final flush)"
        )

    if not allowed_chunks:
        print("No allowed chunks remained after filtering; collection now has 0 records.")
    else:
        print("Vector store persisted successfully.")
    print(f"Collection record count: {store._collection.count()}")
    print(f"Ingestion finished in {perf_counter() - started:.1f}s.")


if __name__ == "__main__":
    run_ingestion()

