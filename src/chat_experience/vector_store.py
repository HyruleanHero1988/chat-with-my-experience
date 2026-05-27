from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings

from chat_experience.config import settings


def get_embeddings() -> OpenAIEmbeddings:
    return OpenAIEmbeddings(model=settings.embedding_model)


def get_chroma_store() -> Chroma:
    return Chroma(
        collection_name="professional_experience",
        persist_directory=str(settings.local_vector_store_dir),
        embedding_function=get_embeddings(),
    )

