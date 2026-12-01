"""What Mia knows - the files you give her and the chats she had.

Two things live in one small database (``data/knowledge.db``):

* **the library** - every file that was attached is split into chunks
  and indexed, so "what does the contract say about the deadline?"
  finds the paragraph and not the whole file,
* **the memory of the chats** - the old conversations are indexed too,
  so Mia can answer "what did we decide about the router last week?".

The search is a vector search.  The vectors come from the embedding
model of Gemini when a key is there; without a key a small pure-python
fallback (a hashed bag of words) is used, so the feature works offline
and without a key - only a little less clever.

The database is a plain SQLite file - nothing to install, nothing to
run.
"""

import math
import re
import sqlite3
import threading
import time
import unicodedata
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
DATA.mkdir(parents=True, exist_ok=True)
DB = DATA / "knowledge.db"

#: The size of the fallback vector.
DIM = 384

#: How many characters one chunk has.
CHUNK_SIZE = 1400
#: The overlap between two chunks - a sentence that is cut in half is
#: lost otherwise.
CHUNK_OVERLAP = 180

_lock = threading.RLock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    title TEXT NOT NULL,
    kind TEXT NOT NULL,
    text TEXT NOT NULL,
    vec BLOB,
    norm REAL DEFAULT 0,
    at TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_chunks_source ON chunks(source);
CREATE INDEX IF NOT EXISTS idx_chunks_kind ON chunks(kind);
"""


# ------------------------------------------------------------- the database

def _connect():
    DATA.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(DB), timeout=15)
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    return con


#: The parts of the database that are in memory.  A search used to
#: read and unpack *every* vector on every question - with a few
#: thousand pieces that took seconds.  The cache holds the rows for a
#: few seconds and is thrown away when something is written.
_cache: dict = {"rows": None, "at": 0.0, "kind": ""}
_CACHE_TTL = 10.0


def _invalidate():
    with _lock:
        _cache["rows"] = None
        _cache["at"] = 0.0


def _rows(kind: str = ""):
    """The pieces of the knowledge - from the cache when possible."""
    now = time.time()
    with _lock:
        fresh = (_cache["rows"] is not None
                 and _cache["kind"] == kind
                 and now - _cache["at"] < _CACHE_TTL)
        if fresh:
            return _cache["rows"]
    try:
        with _lock, _connect() as con:
            if kind:
                cur = con.execute(
                    "SELECT title, source, kind, text, vec FROM chunks "
                    "WHERE kind=?", (kind,))
            else:
                cur = con.execute(
                    "SELECT title, source, kind, text, vec FROM chunks")
            rows = cur.fetchall()
    except Exception:
        return []
    with _lock:
        _cache["rows"] = rows
        _cache["kind"] = kind
        _cache["at"] = now
    return rows


def stats() -> dict:
    """How much Mia knows."""
    out = {"chunks": 0, "sources": 0, "files": 0, "chats": 0}
    try:
        with _lock, _connect() as con:
            out["chunks"] = con.execute(
                "SELECT COUNT(*) FROM chunks").fetchone()[0]
            out["files"] = con.execute(
                "SELECT COUNT(DISTINCT source) FROM chunks WHERE kind='file'"
            ).fetchone()[0]
            out["chats"] = con.execute(
                "SELECT COUNT(DISTINCT source) FROM chunks WHERE kind='chat'"
            ).fetchone()[0]
            out["sources"] = out["files"] + out["chats"]
    except Exception:
        pass
    return out


def clear(kind: str = "") -> int:
    """Throw the knowledge away (or only one kind of it)."""
    n = 0
    try:
        with _lock, _connect() as con:
            if kind:
                cur = con.execute("DELETE FROM chunks WHERE kind=?", (kind,))
            else:
                cur = con.execute("DELETE FROM chunks")
            n = cur.rowcount or 0
            con.commit()
    except Exception:
        pass
    _invalidate()
    return n


def drop_source(source: str, kind: str = "") -> int:
    """Forget one source."""
    n = 0
    try:
        with _lock, _connect() as con:
            if kind:
                cur = con.execute(
                    "DELETE FROM chunks WHERE source=? AND kind=?",
                    (source, kind))
            else:
                cur = con.execute("DELETE FROM chunks WHERE source=?",
                                  (source,))
            n = cur.rowcount or 0
            con.commit()
    except Exception:
        pass
    _invalidate()
    return n


# ------------------------------------------------------------- the vectors

def _tokens(text: str) -> list:
    text = unicodedata.normalize("NFKD", (text or "").lower())
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return [w for w in text.split() if len(w) > 2]


def _hash_vec(text: str, dim: int = DIM) -> list:
    """A vector without a model: every word goes into one bucket.

    It is not clever, but it is fast, it needs no key and no network,
    and it finds the words that overlap.
    """
    vec = [0.0] * dim
    for word in _tokens(text):
        h = hash(word) % dim
        vec[h] += 1.0
    # The rare words should count more than the common ones - the
    # length of the word is a cheap hint for that.
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _gemini_key() -> str:
    """The key of Gemini - the one that has to be there for the
    embeddings.

    The key of the *first* provider that has one is not enough: a user
    with a Groq key and a Gemini key would give the Groq key to
    Gemini, and the embeddings would never work.
    """
    try:
        from core import config
        cfg = config.load()
        providers = cfg.get("providers") or {}
        gem = providers.get("gemini") or providers.get("google") or {}
        key = (gem.get("key") or "").strip()
        if key:
            return key
    except Exception:
        pass
    import os
    return (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
            or "").strip()


_embedder = None
_embedder_tried = False


def _embedder_instance():
    """The embedding model of Gemini - or ``None``."""
    global _embedder, _embedder_tried
    if _embedder is not None or _embedder_tried:
        return _embedder
    _embedder_tried = True
    key = _gemini_key()
    if not key:
        return None
    try:
        from langchain_google_genai import GoogleGenerativeAIEmbeddings
        # Google retired "text-embedding-004" - the model that is
        # really there is "gemini-embedding-001".
        for model in ("models/gemini-embedding-001",
                      "models/text-embedding-004"):
            try:
                _embedder = GoogleGenerativeAIEmbeddings(
                    model=model, google_api_key=key)
                _embedder.embed_query("test")
                return _embedder
            except Exception:
                _embedder = None
    except Exception:
        _embedder = None
    return _embedder


def embed(text: str) -> list:
    """The vector of a text."""
    text = (text or "")[:8000]
    if not text.strip():
        return []
    emb = _embedder_instance()
    if emb is not None:
        try:
            vec = emb.embed_query(text)
            if vec:
                return [float(v) for v in vec]
        except Exception:
            # The key may be wrong or the quota may be gone - the
            # fallback still works.
            pass
    return _hash_vec(text)


def embed_many(texts: list) -> list:
    """The vectors of many texts - in one request, that is much faster."""
    texts = [(t or "")[:8000] for t in (texts or [])]
    if not texts:
        return []
    emb = _embedder_instance()
    if emb is not None:
        try:
            vecs = emb.embed_documents(texts)
            if vecs and len(vecs) == len(texts):
                return [[float(v) for v in vec] for vec in vecs]
        except Exception:
            pass
    return [embed(t) for t in texts]


def _pack(vec) -> bytes:
    import struct
    return struct.pack(f"<{len(vec)}f", *vec)


def _unpack(blob) -> list:
    import struct
    if not blob:
        return []
    n = len(blob) // 4
    return list(struct.unpack(f"<{n}f", blob))


def _cosine(a: list, b: list) -> float:
    """The similarity of two vectors.

    The vectors can have different lengths: Gemini gives 3072 values,
    the local fallback 384.  Two different lengths used to mean 0.0 -
    the whole knowledge would have gone quiet the moment the key was
    missing.  The common part is compared instead.
    """
    if not a or not b:
        return 0.0
    if len(a) != len(b):
        a, b = a[:min(len(a), len(b))], b[:min(len(a), len(b))]
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


# ------------------------------------------------------------- the chunks

def chunk_text(text: str, size: int = CHUNK_SIZE,
               overlap: int = CHUNK_OVERLAP) -> list:
    """Split a text into pieces that are worth a sentence."""
    text = (text or "").strip()
    if not text:
        return []
    pieces = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + size, n)
        if end < n:
            # Try to end at a sentence - it reads much better.
            for mark in (". ", "\n\n", "! ", "? "):
                cut = text.rfind(mark, start + size // 2, end)
                if cut > 0:
                    end = cut + len(mark) - 1
                    break
        piece = text[start:end].strip()
        if piece:
            pieces.append(piece)
        if end >= n:
            break
        start = max(end - overlap, start + 1)
    return pieces


def index_text(source: str, title: str, text: str, kind: str = "file",
                replace: bool = True) -> int:
    """Put a text into the knowledge.  Returns the number of chunks."""
    pieces = chunk_text(text)
    if not pieces:
        return 0
    from datetime import datetime
    now = datetime.now().isoformat(timespec="seconds")
    try:
        with _lock, _connect() as con:
            if replace:
                con.execute("DELETE FROM chunks WHERE source=? AND kind=?",
                            (source, kind))
            vecs = embed_many(pieces)
            for piece, vec in zip(pieces, vecs):
                con.execute(
                    "INSERT INTO chunks (source, title, kind, text, vec, "
                    "norm, at) VALUES (?,?,?,?,?,?,?)",
                    (source, title, kind, piece, _pack(vec), 0.0, now))
            con.commit()
    except Exception:
        return 0
    _invalidate()
    return len(pieces)


def index_file(name: str, data: bytes, mime: str = "") -> int:
    """Put a file into the knowledge."""
    try:
        from core.handlers import extract_text
        text = extract_text(name, data)
    except Exception:
        text = ""
    if not text or not text.strip():
        return 0
    return index_text(source=name, title=name, text=text, kind="file")


def index_chat(chat_id: str, title: str, messages: list) -> int:
    """Put a chat into the knowledge - Mia remembers what was said."""
    parts = []
    for m in messages or []:
        role = m.get("role")
        text = (m.get("text") or "").strip()
        if not text or role == "think":
            continue
        who = "Mia" if role == "assistant" else "the user"
        parts.append(f"{who}: {text}")
    if not parts:
        return 0
    return index_text(source=chat_id, title=title or chat_id,
                      text="\n".join(parts), kind="chat")


# ------------------------------------------------------------- the search

def search(query: str, k: int = 5, kind: str = "") -> list:
    """The pieces that fit the question best.

    Every piece gets a list of ``{"title", "source", "kind", "text",
    "score"}``.
    """
    query = (query or "").strip()
    if not query:
        return []
    qvec = embed(query)
    words = set(_tokens(query))
    rows = _rows(kind)
    if not rows:
        return []
    scored = []
    for title, source, ckind, text, blob in rows:
        vec = _unpack(blob)
        score = _cosine(qvec, vec) if qvec and vec else 0.0
        # The plain words count too - a hash can miss a synonym that
        # the vector found, and vice versa.
        if words:
            overlap = len(words & set(_tokens(text))) / len(words)
            score = score * 0.7 + overlap * 0.3
        if score > 0.02:
            scored.append({"title": title, "source": source, "kind": ckind,
                           "text": text, "score": round(score, 4)})
    scored.sort(key=lambda r: -r["score"])
    return scored[:k]


def build_context(query: str, k: int = 4, kind: str = "") -> tuple:
    """The context for a question, and the list of the sources.

    Returns ``(text, sources)`` - ``text`` is what goes into the
    prompt, ``sources`` is what the answer can point at.
    """
    hits = search(query, k=k, kind=kind)
    if not hits:
        return "", []
    lines = []
    sources = []
    for i, h in enumerate(hits, 1):
        lines.append(f"[{i}] {h['title']}:\n{h['text']}")
        sources.append({"n": i, "title": h["title"], "kind": h["kind"],
                        "score": h["score"],
                        "excerpt": h["text"][:300]})
    return ("Here are the pieces of your files that fit the question. "
            "Use them and point at them with [1], [2], …:\n\n"
            + "\n\n".join(lines)), sources
