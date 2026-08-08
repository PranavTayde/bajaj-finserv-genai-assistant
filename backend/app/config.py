import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama")

    LLM_MODEL = os.getenv(
        "LLM_MODEL",
        "qwen2.5-coder:1.5b"
    )

    OLLAMA_BASE_URL = os.getenv(
        "OLLAMA_BASE_URL",
        "http://localhost:11434"
    )

    # Kept because RAGService expects this setting.
    # Current RAG implementation uses TF-IDF + cosine similarity,
    # not OpenAI embeddings.
    EMBEDDING_MODEL = os.getenv(
        "EMBEDDING_MODEL",
        ""
    )

    TOP_K = int(
        os.getenv("RAG_TOP_K", "4")
    )

    RAG_MIN_SCORE = float(
        os.getenv("RAG_MIN_SCORE", "0.20")
    )

    MAX_HISTORY = int(
        os.getenv("MAX_HISTORY", "6")
    )

    DEMO_MOBILE = os.getenv(
        "DEMO_MOBILE",
        "6148099618"
    )

    AS_OF_DATE = os.getenv(
        "AS_OF_DATE",
        "2026-06-30"
    )

    DATA_DIR = os.path.join(
        os.path.dirname(__file__),
        "data"
    )


settings = Settings()