# backend/langchain_setup.py
import os
from typing import List, Dict, Optional
from langchain.chains import ConversationalRetrievalChain
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.vectorstores import FAISS
from langchain.memory import ConversationBufferMemory
from langchain.embeddings.openai import OpenAIEmbeddings
from langchain.chat_models import ChatOpenAI
from langchain.document_loaders import (
    PyPDFLoader,
    TextLoader,
    UnstructuredWordDocumentLoader,
    WebBaseLoader
)
from langchain.schema import Document
from PyPDF2 import PdfReader

# Enhanced storage for multiple vector stores and session management
_vectorstore = None
_session_memories = {}  # session_id -> ConversationBufferMemory
_document_metadata = {}  # Track ingested documents

def get_vectorstore():
    global _vectorstore
    if _vectorstore is None:
        embeddings = OpenAIEmbeddings(openai_api_key=os.getenv("GROQ_API_KEY"))
        # Initialize with a default document
        _vectorstore = FAISS.from_texts(
            ["Hello! I'm your document assistant. You can upload PDFs, Word documents, text files, or provide web URLs for me to analyze and answer questions about."], 
            embeddings
        )
    return _vectorstore

def get_embeddings():
    """Get embeddings instance with proper error handling"""
    try:
        return OpenAIEmbeddings(openai_api_key=os.getenv("GROQ_API_KEY"))
    except Exception as e:
        raise Exception(f"Failed to initialize embeddings: {str(e)}")

def get_session_memory(session_id: str = "default") -> ConversationBufferMemory:
    """Get or create conversation memory for a session"""
    if session_id not in _session_memories:
        _session_memories[session_id] = ConversationBufferMemory(
            memory_key="chat_history", 
            return_messages=True,
            output_key="answer"
        )
    return _session_memories[session_id]

def clear_session_memory(session_id: str = "default"):
    """Clear conversation memory for a session"""
    if session_id in _session_memories:
        del _session_memories[session_id]

# ===== NEW: Enhanced Document Ingestion =====

def load_document(file_path: str, file_type: str = "pdf") -> List[Document]:
    """
    Load document based on file type with proper error handling
    Supports: pdf, txt, docx, web_url
    """
    try:
        if file_type == "pdf":
            # Use PyPDFLoader for better PDF handling
            loader = PyPDFLoader(file_path)
            return loader.load()
        
        elif file_type == "txt":
            loader = TextLoader(file_path, encoding='utf-8')
            return loader.load()
        
        elif file_type == "docx":
            loader = UnstructuredWordDocumentLoader(file_path)
            return loader.load()
        
        elif file_type == "web_url":
            loader = WebBaseLoader(file_path)
            return loader.load()
        
        else:
            raise ValueError(f"Unsupported file type: {file_type}")
            
    except Exception as e:
        raise Exception(f"Failed to load {file_type} document: {str(e)}")

def split_documents(documents: List[Document], chunk_size: int = 1000, chunk_overlap: int = 100) -> List[str]:
    """Split documents into chunks with configurable parameters"""
    try:
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=len,
        )
        
        if isinstance(documents[0], Document):
            texts = [doc.page_content for doc in documents]
        else:
            texts = documents
            
        return splitter.split_text("\n\n".join(texts))
        
    except Exception as e:
        raise Exception(f"Failed to split documents: {str(e)}")

def ingest_document(file_path: str, file_type: str = "pdf", session_id: str = "default") -> Dict:
    """
    Enhanced document ingestion with metadata tracking
    Returns ingestion status and metadata
    """
    global _vectorstore, _document_metadata
    
    try:
        # Load document
        documents = load_document(file_path, file_type)
        if not documents:
            return {"success": False, "error": "No content extracted from document"}
        
        # Split into chunks
        chunks = split_documents(documents)
        if not chunks:
            return {"success": False, "error": "No text chunks generated from document"}
        
        # Get embeddings
        embeddings = get_embeddings()
        
        # Create or update vector store
        if _vectorstore is None:
            _vectorstore = FAISS.from_texts(chunks, embeddings)
        else:
            _vectorstore.add_texts(chunks)
        
        # Track document metadata
        doc_id = f"{session_id}_{os.path.basename(file_path)}"
        _document_metadata[doc_id] = {
            "file_path": file_path,
            "file_type": file_type,
            "chunk_count": len(chunks),
            "session_id": session_id,
            "ingested_at": os.path.getctime(file_path)
        }
        
        # Clear session memory to start fresh with new document
        clear_session_memory(session_id)
        
        return {
            "success": True,
            "chunks_processed": len(chunks),
            "document_id": doc_id,
            "file_type": file_type
        }
        
    except Exception as e:
        return {"success": False, "error": str(e)}

# ===== NEW: Web URL Ingestion =====

def ingest_web_url(url: str, session_id: str = "default") -> Dict:
    """
    Ingest content from a web URL
    """
    try:
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url
            
        return ingest_document(url, "web_url", session_id)
        
    except Exception as e:
        return {"success": False, "error": f"Failed to ingest web URL: {str(e)}"}

# ===== NEW: Document Management =====

def get_ingested_documents(session_id: str = "default") -> List[Dict]:
    """Get list of ingested documents for a session"""
    session_docs = []
    for doc_id, metadata in _document_metadata.items():
        if metadata["session_id"] == session_id:
            session_docs.append({
                "document_id": doc_id,
                "file_name": os.path.basename(metadata["file_path"]),
                "file_type": metadata["file_type"],
                "chunk_count": metadata["chunk_count"]
            })
    return session_docs

def clear_documents(session_id: str = "default"):
    """Clear all documents for a session"""
    global _vectorstore, _document_metadata
    
    # Remove session documents from metadata
    docs_to_remove = [
        doc_id for doc_id, metadata in _document_metadata.items() 
        if metadata["session_id"] == session_id
    ]
    
    for doc_id in docs_to_remove:
        del _document_metadata[doc_id]
    
    # Reset vector store (simplified approach - in production, you'd want more granular management)
    if docs_to_remove:
        _vectorstore = None
        clear_session_memory(session_id)
    
    return len(docs_to_remove)

# ===== Enhanced PDF Functions (Backward Compatible) =====

def ingest_pdf(file_path, session_id: str = "default"):
    """
    Original function maintained for backward compatibility
    Now uses enhanced ingestion system
    """
    result = ingest_document(file_path, "pdf", session_id)
    if not result["success"]:
        raise Exception(result["error"])

# ===== Enhanced Question Answering =====

def ask_pdf(question: str, session_id: str = "default", temperature: float = 0, model: str = None) -> Dict:
    """
    Enhanced question answering with session support and better error handling
    Returns comprehensive response with metadata
    """
    try:
        vs = get_vectorstore()
        if vs is None:
            return {
                "success": False,
                "error": "No documents have been ingested yet. Please upload a document first.",
                "answer": None
            }
        
        retriever = vs.as_retriever(search_kwargs={"k": 3})
        memory = get_session_memory(session_id)
        
        llm = ChatOpenAI(
            openai_api_key=os.getenv("GROQ_API_KEY"),
            temperature=temperature,
            model_name=model or os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")
        )
        
        qa_chain = ConversationalRetrievalChain.from_llm(
            llm=llm, 
            retriever=retriever, 
            memory=memory,
            return_source_documents=True
        )
        
        result = qa_chain({"question": question})
        
        # Extract source information
        source_docs = []
        if "source_documents" in result:
            for doc in result["source_documents"]:
                if hasattr(doc, 'page_content'):
                    source_docs.append({
                        "content": doc.page_content[:200] + "..." if len(doc.page_content) > 200 else doc.page_content,
                        "metadata": getattr(doc, 'metadata', {})
                    })
        
        return {
            "success": True,
            "answer": result["answer"],
            "sources": source_docs,
            "session_id": session_id,
            "model_used": model or os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "answer": None,
            "session_id": session_id
        }

# ===== NEW: Advanced Query Functions =====

def ask_document(question: str, session_id: str = "default", **kwargs) -> Dict:
    """
    Enhanced alias for ask_pdf with additional parameters
    """
    temperature = kwargs.get('temperature', 0)
    model = kwargs.get('model')
    return ask_pdf(question, session_id, temperature, model)

def summarize_document(session_id: str = "default") -> Dict:
    """
    Generate a summary of the ingested document
    """
    try:
        summary_prompt = """
        Please provide a comprehensive summary of the document content. 
        Include main topics, key points, and important findings or conclusions.
        Structure your summary with clear sections and bullet points where appropriate.
        """
        
        result = ask_pdf(summary_prompt, session_id, temperature=0.2)
        
        if result["success"]:
            return {
                "success": True,
                "summary": result["answer"],
                "session_id": session_id
            }
        else:
            return result
            
    except Exception as e:
        return {
            "success": False,
            "error": f"Failed to generate summary: {str(e)}",
            "session_id": session_id
        }

def extract_key_concepts(session_id: str = "default", max_concepts: int = 10) -> Dict:
    """
    Extract key concepts and topics from the ingested document
    """
    try:
        concepts_prompt = f"""
        Extract the main concepts, topics, and key terms from this document. 
        Return them as a JSON array of concepts, each with a 'concept' field and 'importance' field (high/medium/low).
        Limit to {max_concepts} most important concepts.
        """
        
        result = ask_pdf(concepts_prompt, session_id, temperature=0)
        
        if result["success"]:
            return {
                "success": True,
                "concepts": result["answer"],
                "session_id": session_id
            }
        else:
            return result
            
    except Exception as e:
        return {
            "success": False,
            "error": f"Failed to extract concepts: {str(e)}",
            "session_id": session_id
        }

# ===== NEW: Health Check =====

def get_system_status() -> Dict:
    """Get current system status and statistics"""
    return {
        "vectorstore_initialized": _vectorstore is not None,
        "active_sessions": len(_session_memories),
        "total_documents": len(_document_metadata),
        "sessions": list(_session_memories.keys()),
        "document_types": list(set([meta["file_type"] for meta in _document_metadata.values()]))
    }