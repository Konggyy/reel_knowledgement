"""
Embeddings semánticos con sentence-transformers + FAISS.
Indexa notas para búsqueda por texto libre.
"""
import json
import numpy as np
import faiss
from pathlib import Path
from sentence_transformers import SentenceTransformer

from src.config import EMBEDDINGS_DIR


MODEL_NAME = "all-MiniLM-L6-v2"
INDEX_PATH = EMBEDDINGS_DIR / "faiss.index"
META_PATH = EMBEDDINGS_DIR / "index_meta.json"

# Cache del modelo
_model = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        print(f"[EMBEDDINGS] Cargando modelo {MODEL_NAME}...")
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def _load_index() -> tuple[faiss.IndexFlatL2 | None, list[dict]]:
    """Carga índice FAISS y metadata existentes."""
    meta = []
    index = None

    if META_PATH.exists():
        with open(META_PATH, 'r', encoding='utf-8') as f:
            meta = json.load(f)

    if INDEX_PATH.exists() and meta:
        index = faiss.read_index(str(INDEX_PATH))

    return index, meta


def _save_index(index: faiss.IndexFlatL2, meta: list[dict]):
    """Persiste índice FAISS y metadata."""
    EMBEDDINGS_DIR.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(INDEX_PATH))
    with open(META_PATH, 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)


def add_to_index(note_path: Path, title: str, summary: str, tags: list[str]):
    """
    Añade una nota al índice de embeddings.
    El texto indexado es: título + resumen (lo más representativo).
    """
    model = _get_model()
    index, meta = _load_index()

    # Texto a embeddear
    text = f"{title}. {summary}"
    embedding = model.encode([text], normalize_embeddings=True)

    # Crear o actualizar índice
    dim = embedding.shape[1]
    if index is None:
        index = faiss.IndexFlatIP(dim)  # Inner product (cosine similarity con embeddings normalizados)

    index.add(embedding.astype(np.float32))
    meta.append({
        "note_path": str(note_path),
        "title": title,
        "summary": summary,
        "tags": tags,
    })

    _save_index(index, meta)
    print(f"[EMBEDDINGS] ✅ Indexada: '{title}'")


def search(query: str, top_k: int = 5) -> list[dict]:
    """
    Busca notas similares a una query de texto libre.
    Devuelve lista de {note_path, title, summary, tags, score}.
    """
    model = _get_model()
    index, meta = _load_index()

    if index is None or not meta:
        print("[EMBEDDINGS] ⚠️ Índice vacío, no hay notas indexadas.")
        return []

    # Embeddear query
    query_embedding = model.encode([query], normalize_embeddings=True).astype(np.float32)

    # Buscar
    k = min(top_k, len(meta))
    scores, indices = index.search(query_embedding, k)

    results = []
    for score, idx in zip(scores[0], indices[0]):
        if idx < len(meta):
            result = meta[idx].copy()
            result["score"] = float(score)
            results.append(result)

    return results


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Uso: python -m src.pipeline.embeddings 'tu búsqueda aquí'")
        sys.exit(1)

    query = " ".join(sys.argv[1:])
    results = search(query)

    if not results:
        print("No se encontraron resultados.")
    else:
        print(f"\n🔍 Resultados para: '{query}'\n")
        for i, r in enumerate(results, 1):
            print(f"{i}. [{r['score']:.3f}] {r['title']}")
            print(f"   {r['summary'][:100]}...")
            print(f"   📄 {r['note_path']}")
            print()
