
from pathlib import Path
from functools import lru_cache

from langchain_community.document_loaders import (
    PyPDFLoader,
    TextLoader,
    Docx2txtLoader
)

from langchain_text_splitters import (
    RecursiveCharacterTextSplitter
)

from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma


# ==========================================
# CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

KNOWLEDGE_BASE = BASE_DIR / "knowledge_base"

VECTOR_STORE = BASE_DIR / "vector_store"

COLLECTION_NAME = "company_policies"

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

CHUNK_SIZE = 1000

CHUNK_OVERLAP = 200

TOP_K = 3


# ==========================================
# EMBEDDING MODEL
# ==========================================

@lru_cache(maxsize=1)
def get_embeddings():

    embeddings = HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True}
    )

    return embeddings


# ==========================================
# LOAD DOCUMENTS
# ==========================================

def load_documents():

    KNOWLEDGE_BASE.mkdir(
        parents=True,
        exist_ok=True
    )

    documents = []

    for file_path in sorted(KNOWLEDGE_BASE.rglob("*")):

        if not file_path.is_file():
            continue

        extension = file_path.suffix.lower()

        if extension == ".pdf":

            loader = PyPDFLoader(str(file_path))

        elif extension == ".txt":

            loader = TextLoader(
                str(file_path),
                encoding="utf-8"
            )

        elif extension == ".docx":

            loader = Docx2txtLoader(str(file_path))

        else:

            continue

        loaded_documents = loader.load()

        for document in loaded_documents:

            document.metadata["source"] = str(
                file_path.relative_to(KNOWLEDGE_BASE)
            )

        documents.extend(loaded_documents)

        print(f"Loaded: {file_path.name}")

    print(f"Total documents/pages: {len(documents)}")

    return documents


# ==========================================
# SPLIT DOCUMENTS
# ==========================================

def split_documents(documents):

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP
    )

    chunks = splitter.split_documents(documents)

    chunks = [
        chunk for chunk in chunks
        if chunk.page_content.strip()
    ]

    print(f"Total chunks: {len(chunks)}")

    return chunks


# ==========================================
# CONNECT TO VECTOR DATABASE
# ==========================================

@lru_cache(maxsize=1)
def get_vector_store():

    VECTOR_STORE.mkdir(
        parents=True,
        exist_ok=True
    )

    vector_db = Chroma(
        collection_name=COLLECTION_NAME,
        persist_directory=str(VECTOR_STORE),
        embedding_function=get_embeddings(),
        collection_metadata={"hnsw:space": "cosine"}
    )

    return vector_db


# ==========================================
# BUILD / REBUILD KNOWLEDGE BASE
# ==========================================

def build_knowledge_base():

    print("\nBuilding company knowledge base...\n")

    documents = load_documents()

    if not documents:

        raise ValueError(
            "No supported documents found in knowledge_base."
        )

    chunks = split_documents(documents)

    if not chunks:

        raise ValueError(
            "No readable text found in policy documents."
        )

    vector_db = get_vector_store()

    # Clear existing records to avoid duplicates
    existing_ids = vector_db.get()["ids"]

    if existing_ids:

        vector_db.delete(ids=existing_ids)

        print("Previous vector records removed.")

    # Generate embeddings and store chunks
    vector_db.add_documents(chunks)

    print("\nKnowledge base created successfully.")

    return {
        "success": True,
        "documents": len(documents),
        "chunks": len(chunks),
        "collection": COLLECTION_NAME
    }


# ==========================================
# RETRIEVE RELEVANT DOCUMENTS
# ==========================================

def retrieve_documents(query, top_k=TOP_K):

    if not isinstance(query, str) or not query.strip():

        raise ValueError("Query cannot be empty.")

    if not isinstance(top_k, int) or not 1 <= top_k <= 10:

        raise ValueError("top_k must be between 1 and 10.")

    vector_db = get_vector_store()

    results = vector_db.similarity_search_with_score(
        query=query.strip(),
        k=top_k
    )

    retrieved_documents = []

    for document, score in results:

        page = document.metadata.get("page")

        retrieved_documents.append({

            "content": document.page_content,

            "source": document.metadata.get(
                "source",
                "Unknown"
            ),

            "page": page + 1 if isinstance(page, int) else None,

            "distance": round(float(score), 4)

        })

    return retrieved_documents


# ==========================================
# FORMAT RETRIEVED CONTEXT
# ==========================================

def get_policy_context(query):

    documents = retrieve_documents(query)

    if not documents:

        return "No policy information found."

    context = []

    for index, document in enumerate(documents, start=1):

        source = document["source"]

        page = document["page"]

        content = document["content"]

        context.append(

            f"Document {index}\n"
            f"Source: {source}\n"
            f"Page: {page if page is not None else 'N/A'}\n"
            f"Content:\n{content}"

        )

    return "\n\n".join(context)


# ==========================================
# RAG TOOL FOR AI AGENT
# ==========================================

def search_company_policy(query: str):

    documents = retrieve_documents(query)

    return {

        "success": bool(documents),

        "query": query,

        "total_results": len(documents),

        "documents": documents

    }


# ==========================================
# TEST RAG SYSTEM
# ==========================================

if __name__ == "__main__":

    result = build_knowledge_base()

    print(result)

    print("\nCompany Policy RAG System Ready")
    print("Type 'exit' to stop.\n")

    while True:

        query = input("Enter your question: ").strip()

        if query.lower() == "exit":

            break

        if not query:

            continue

        results = retrieve_documents(query)

        for index, document in enumerate(results, start=1):

            print(f"\nResult {index}")

            print("-" * 60)

            print("Source:", document["source"])

            print("Page:", document["page"])

            print("Distance:", document["distance"])

            print("\nContent:")

            print(document["content"])

        print("\n" + "=" * 60)
