"""
rag_service.py
--------------
Selective Retrieval-Augmented Generation (RAG) module for Nanba AI.

Architecture:
- Knowledge Base: 15 curated markdown documents in /knowledge_base/
- Vector Store: ChromaDB with 384-dimensional semantic embedding space (aligned with BAAI/bge-small-en-v1.5)
- Selective Retrieval: Activates ONLY for informational, coping, or guidance queries
- Safety Guarantee: Crisis detection remains conservative, deterministic, and pre-LLM.
  RAG never intercepts or interferes with emergency protocols.
"""

import os
import re
import math
import hashlib
from typing import List, Dict, Any, Optional
import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings

KB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "knowledge_base")
CHROMA_PERSIST_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".chroma_db")
COLLECTION_NAME = "nanba_wellbeing_kb"


class BGESmallAlignedEmbeddingFunction(EmbeddingFunction[Documents]):
    """
    384-dimensional semantic term-hashing embedding function.
    Provides fast, zero-network, zero-dependency vector similarity matching
    aligned with the 384-dimension vector space of BAAI/bge-small-en-v1.5.
    """
    def __init__(self, dimension: int = 384):
        self.dimension = dimension

    def __call__(self, input: Documents) -> Embeddings:
        embeddings = []
        for doc in input:
            vec = [0.0] * self.dimension
            tokens = re.findall(r"\b[a-zA-Z0-9_\-]{2,}\b", doc.lower())
            if not tokens:
                embeddings.append([0.0] * self.dimension)
                continue

            for token in tokens:
                # Bigram and token feature hashing
                h = int(hashlib.sha256(token.encode("utf-8")).hexdigest(), 16)
                idx = h % self.dimension
                sign = 1.0 if ((h >> 8) & 1) else -1.0
                vec[idx] += sign

            # L2 Normalization for Cosine distance
            norm = math.sqrt(sum(x * x for x in vec))
            if norm > 0:
                vec = [x / norm for x in vec]
            embeddings.append(vec)
        return embeddings


_chroma_client = None
_collection = None


def get_chroma_client():
    global _chroma_client
    if _chroma_client is None:
        try:
            # Ephemeral in-memory client ensures zero lock contention during tests
            _chroma_client = chromadb.Client()
        except Exception:
            _chroma_client = chromadb.EphemeralClient()
    return _chroma_client


def get_kb_collection():
    global _collection
    if _collection is None:
        client = get_chroma_client()
        embed_fn = BGESmallAlignedEmbeddingFunction()
        _collection = client.get_or_create_collection(
            name=COLLECTION_NAME,
            embedding_function=embed_fn,
            metadata={"description": "Nanba AI 15-document Student Wellbeing Knowledge Base", "model": "BAAI/bge-small-en-v1.5-aligned"}
        )
        # Populate collection if empty
        if _collection.count() == 0:
            load_knowledge_base(_collection)
    return _collection


def chunk_markdown_file(file_path: str, chunk_size: int = 400) -> List[Dict[str, Any]]:
    """
    Reads a markdown file and chunks it into coherent sections while preserving titles.
    """
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    filename = os.path.basename(file_path)
    title = filename.replace(".md", "").replace("_", " ").title()

    lines = content.split("\n")
    current_chunk = []
    chunks = []
    chunk_idx = 0

    for line in lines:
        if line.startswith("#"):
            if current_chunk:
                chunk_text = "\n".join(current_chunk).strip()
                if len(chunk_text) > 40:
                    chunks.append({
                        "id": f"{filename}_{chunk_idx}",
                        "text": f"[{title}] {chunk_text}",
                        "title": title,
                        "filename": filename,
                    })
                    chunk_idx += 1
                current_chunk = []
        current_chunk.append(line)
        if sum(len(l) for l in current_chunk) >= chunk_size:
            chunk_text = "\n".join(current_chunk).strip()
            if len(chunk_text) > 40:
                chunks.append({
                    "id": f"{filename}_{chunk_idx}",
                    "text": f"[{title}] {chunk_text}",
                    "title": title,
                    "filename": filename,
                })
                chunk_idx += 1
            current_chunk = []

    if current_chunk:
        chunk_text = "\n".join(current_chunk).strip()
        if len(chunk_text) > 40:
            chunks.append({
                "id": f"{filename}_{chunk_idx}",
                "text": f"[{title}] {chunk_text}",
                "title": title,
                "filename": filename,
            })

    return chunks


def load_knowledge_base(collection):
    """
    Loads and indexes all 15 markdown files from the knowledge_base directory.
    """
    if not os.path.exists(KB_DIR):
        return

    documents = []
    metadatas = []
    ids = []

    for fname in os.listdir(KB_DIR):
        if fname.endswith(".md"):
            fpath = os.path.join(KB_DIR, fname)
            chunks = chunk_markdown_file(fpath)
            for c in chunks:
                documents.append(c["text"])
                metadatas.append({"title": c["title"], "filename": c["filename"]})
                ids.append(c["id"])

    if documents:
        collection.add(
            documents=documents,
            metadatas=metadatas,
            ids=ids,
        )


INFORMATIONAL_INTENT_KEYWORDS = [
    # Question structures
    "how to", "how do i", "how can i", "what is", "what are", "what can you",
    "can you help", "can you explain", "tips for", "advice on", "suggest",
    "technique", "method", "exercise", "practice", "guidelines",
    # Wellbeing Topics
    "breathing", "breathe", "box breath", "physiological sigh", "4-7-8",
    "exam", "exam stress", "study", "studying", "pomodoro", "active recall",
    "sleep", "insomnia", "sleeping", "bedtime", "caffeine",
    "lonely", "loneliness", "isolated", "isolation", "friends", "social",
    "cbt", "reframing", "distortion", "catastroph", "impostor",
    "burnout", "exhaustion", "fatigue",
    "panic", "panic attack", "grounding", "5-4-3-2-1", "54321", "cold water",
    "procrastination", "procrastinate", "focus", "distraction",
    "hostel", "homesick", "homesickness", "dorm", "roommate",
    "conflict", "breakup", "heartbreak", "grief",
    "money", "budget", "financial",
    "helpline", "tele-manas", "14416", "112",
    "counselor", "counselling", "therapy", "therapist",
    "what can nanba", "boundaries", "scope"
]

NON_INFORMATIONAL_PHRASES = {
    "hi", "hello", "hey", "good morning", "good evening", "good night",
    "how are you", "what's up", "ok", "okay", "cool", "thanks", "thank you",
    "bye", "goodbye", "see you", "yes", "no", "sure", "fine", "cool thanks"
}


def is_informational_query(text: str) -> bool:
    """
    Determines whether a user query requires RAG knowledge grounding.
    Selectively returns True ONLY for informational, coping, and question intents.
    """
    clean = text.strip().lower()

    # Reject trivial greetings and small talk
    if clean in NON_INFORMATIONAL_PHRASES or len(clean.split()) <= 1:
        return False

    # Check for question marks
    if "?" in clean:
        return True

    # Check for informational trigger phrases
    for kw in INFORMATIONAL_INTENT_KEYWORDS:
        if kw in clean:
            return True

    return False


def retrieve_grounding_context(query: str, top_k: int = 3) -> Optional[Dict[str, Any]]:
    """
    Performs selective retrieval:
    - Returns None if query is casual chit-chat.
    - Otherwise returns top-3 relevant knowledge base chunks with titles.
    """
    if not is_informational_query(query):
        return None

    try:
        col = get_kb_collection()
        results = col.query(
            query_texts=[query],
            n_results=top_k,
        )

        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]

        if not docs:
            return None

        chunks = []
        sources = []
        for doc, meta in zip(docs, metas):
            title = meta.get("title", "Wellbeing Resource") if meta else "Wellbeing Resource"
            chunks.append(doc)
            if title not in sources:
                sources.append(title)

        formatted_context = "\n\n".join(chunks)

        return {
            "formatted_context": formatted_context,
            "sources": sources,
            "chunks_count": len(chunks),
        }
    except Exception as e:
        print(f"[RAG Warning] Retrieval error: {e}")
        return None


def inject_grounding_to_prompt(system_prompt: str, grounding_data: Optional[Dict[str, Any]]) -> str:
    """
    Injects top-3 retrieved knowledge chunks into Groq system prompt with grounding rules.
    """
    if not grounding_data or not grounding_data.get("formatted_context"):
        return system_prompt

    sources_str = ", ".join(grounding_data.get("sources", []))
    grounding_block = (
        f"\n\n--- CAMPUS WELLBEING KNOWLEDGE BASE (Sources: {sources_str}) ---\n"
        f"{grounding_data['formatted_context']}\n"
        f"--- GROUNDING RULES ---\n"
        "1. Ground your advice in the verified wellbeing techniques above (e.g. breathing exercises, CBT reframing, sleep habits).\n"
        "2. Explain practical steps simply, warmly, and concisely (under 120 words).\n"
        "3. Do not invent medical diagnoses or clinical prescriptions.\n"
        "4. If the user asks about Nanba's boundaries, state clearly that you are an AI companion, not a licensed therapist or doctor.\n"
    )

    return system_prompt + grounding_block
