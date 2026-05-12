# backend/routes_langchain.py
from flask import Blueprint, request, jsonify
from .langchain_setup import (
    get_vectorstore,
    ingest_document,
    ingest_web_url,
    ask_document,
    summarize_document,
    extract_key_concepts,
    get_ingested_documents,
    clear_documents,
    get_system_status,
    ask_pdf  # Backward compatibility
)
import os
import uuid

langchain_bp = Blueprint("langchain_bp", __name__)

# ===== Enhanced Chat Route =====

@langchain_bp.route("/api/langchain/chat", methods=["POST"])
def langchain_chat():
    """
    Enhanced chat endpoint with session support and better error handling
    """
    try:
        data = request.get_json()
        prompt = data.get("prompt", "")
        session_id = data.get("session_id", str(uuid.uuid4()))
        temperature = data.get("temperature", 0.7)
        model = data.get("model", os.getenv("OPENAI_MODEL", "gpt-3.5-turbo"))
        
        if not prompt:
            return jsonify({"success": False, "error": "No prompt provided"}), 400

        # Use the enhanced ask_document function which handles sessions
        result = ask_document(
            question=prompt,
            session_id=session_id,
            temperature=temperature,
            model=model
        )
        
        if result["success"]:
            return jsonify({
                "success": True,
                "reply": result["answer"],
                "session_id": session_id,
                "model_used": result.get("model_used", model),
                "sources": result.get("sources", [])
            })
        else:
            return jsonify({
                "success": False,
                "error": result.get("error", "Chat failed"),
                "session_id": session_id
            }), 500
            
    except Exception as e:
        return jsonify({
            "success": False, 
            "error": str(e)
        }), 500

# ===== NEW: Document Ingestion Routes =====

@langchain_bp.route("/api/langchain/ingest/pdf", methods=["POST"])
def ingest_pdf_document():
    """
    Ingest PDF document for RAG conversations
    """
    try:
        if 'file' not in request.files:
            return jsonify({"success": False, "error": "No file provided"}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({"success": False, "error": "No file selected"}), 400
        
        if not file.filename.lower().endswith('.pdf'):
            return jsonify({"success": False, "error": "File must be a PDF"}), 400
        
        # Save file temporarily
        import tempfile
        with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp_file:
            file.save(tmp_file.name)
            tmp_path = tmp_file.name
        
        # Ingest document
        session_id = request.form.get('session_id', str(uuid.uuid4()))
        result = ingest_document(tmp_path, "pdf", session_id)
        
        # Clean up temp file
        try:
            os.unlink(tmp_path)
        except:
            pass
        
        if result["success"]:
            return jsonify({
                "success": True,
                "message": "PDF ingested successfully",
                "session_id": session_id,
                "document_id": result["document_id"],
                "chunks_processed": result["chunks_processed"]
            })
        else:
            return jsonify({
                "success": False,
                "error": result.get("error", "PDF ingestion failed"),
                "session_id": session_id
            }), 500
            
    except Exception as e:
        return jsonify({
            "success": False, 
            "error": str(e)
        }), 500

@langchain_bp.route("/api/langchain/ingest/text", methods=["POST"])
def ingest_text_document():
    """
    Ingest text document for RAG conversations
    """
    try:
        if 'file' not in request.files:
            return jsonify({"success": False, "error": "No file provided"}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({"success": False, "error": "No file selected"}), 400
        
        # Check if it's a text file
        allowed_extensions = {'.txt', '.md', '.csv'}
        file_ext = os.path.splitext(file.filename.lower())[1]
        if file_ext not in allowed_extensions:
            return jsonify({
                "success": False, 
                "error": f"File type not supported. Use: {', '.join(allowed_extensions)}"
            }), 400
        
        # Save file temporarily
        import tempfile
        with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as tmp_file:
            file.save(tmp_file.name)
            tmp_path = tmp_file.name
        
        # Ingest document
        session_id = request.form.get('session_id', str(uuid.uuid4()))
        result = ingest_document(tmp_path, "txt", session_id)
        
        # Clean up temp file
        try:
            os.unlink(tmp_path)
        except:
            pass
        
        if result["success"]:
            return jsonify({
                "success": True,
                "message": "Text document ingested successfully",
                "session_id": session_id,
                "document_id": result["document_id"],
                "chunks_processed": result["chunks_processed"]
            })
        else:
            return jsonify({
                "success": False,
                "error": result.get("error", "Text ingestion failed"),
                "session_id": session_id
            }), 500
            
    except Exception as e:
        return jsonify({
            "success": False, 
            "error": str(e)
        }), 500

@langchain_bp.route("/api/langchain/ingest/url", methods=["POST"])
def ingest_web_content():
    """
    Ingest content from a web URL for RAG conversations
    """
    try:
        data = request.get_json()
        url = data.get("url", "").strip()
        session_id = data.get("session_id", str(uuid.uuid4()))
        
        if not url:
            return jsonify({"success": False, "error": "No URL provided"}), 400
        
        # Validate URL format
        if not url.startswith(('http://', 'https://')):
            return jsonify({"success": False, "error": "Invalid URL format"}), 400
        
        result = ingest_web_url(url, session_id)
        
        if result["success"]:
            return jsonify({
                "success": True,
                "message": "Web content ingested successfully",
                "session_id": session_id,
                "document_id": result["document_id"],
                "chunks_processed": result["chunks_processed"]
            })
        else:
            return jsonify({
                "success": False,
                "error": result.get("error", "URL ingestion failed"),
                "session_id": session_id
            }), 500
            
    except Exception as e:
        return jsonify({
            "success": False, 
            "error": str(e)
        }), 500

# ===== NEW: Document Analysis Routes =====

@langchain_bp.route("/api/langchain/summarize", methods=["POST"])
def summarize_document_route():
    """
    Generate a summary of the ingested document
    """
    try:
        data = request.get_json()
        session_id = data.get("session_id", "default")
        
        result = summarize_document(session_id)
        
        if result["success"]:
            return jsonify({
                "success": True,
                "summary": result["summary"],
                "session_id": session_id
            })
        else:
            return jsonify({
                "success": False,
                "error": result.get("error", "Summarization failed"),
                "session_id": session_id
            }), 500
            
    except Exception as e:
        return jsonify({
            "success": False, 
            "error": str(e)
        }), 500

@langchain_bp.route("/api/langchain/concepts", methods=["POST"])
def extract_concepts_route():
    """
    Extract key concepts from the ingested document
    """
    try:
        data = request.get_json()
        session_id = data.get("session_id", "default")
        max_concepts = data.get("max_concepts", 10)
        
        result = extract_key_concepts(session_id, max_concepts)
        
        if result["success"]:
            return jsonify({
                "success": True,
                "concepts": result["concepts"],
                "session_id": session_id,
                "max_concepts": max_concepts
            })
        else:
            return jsonify({
                "success": False,
                "error": result.get("error", "Concept extraction failed"),
                "session_id": session_id
            }), 500
            
    except Exception as e:
        return jsonify({
            "success": False, 
            "error": str(e)
        }), 500

# ===== NEW: Document Management Routes =====

@langchain_bp.route("/api/langchain/documents", methods=["GET"])
def list_documents():
    """
    List all ingested documents for a session
    """
    try:
        session_id = request.args.get('session_id', 'default')
        
        documents = get_ingested_documents(session_id)
        
        return jsonify({
            "success": True,
            "documents": documents,
            "session_id": session_id,
            "count": len(documents)
        })
        
    except Exception as e:
        return jsonify({
            "success": False, 
            "error": str(e)
        }), 500

@langchain_bp.route("/api/langchain/documents/clear", methods=["POST"])
def clear_session_documents():
    """
    Clear all documents for a session
    """
    try:
        data = request.get_json()
        session_id = data.get("session_id", "default")
        
        cleared_count = clear_documents(session_id)
        
        return jsonify({
            "success": True,
            "message": f"Cleared {cleared_count} documents",
            "session_id": session_id,
            "documents_cleared": cleared_count
        })
        
    except Exception as e:
        return jsonify({
            "success": False, 
            "error": str(e)
        }), 500

# ===== NEW: System Status Route =====

@langchain_bp.route("/api/langchain/status", methods=["GET"])
def system_status():
    """
    Get system status and statistics
    """
    try:
        status = get_system_status()
        
        return jsonify({
            "success": True,
            "status": status
        })
        
    except Exception as e:
        return jsonify({
            "success": False, 
            "error": str(e)
        }), 500

# ===== Backward Compatibility Routes =====

@langchain_bp.route("/api/langchain/chat/legacy", methods=["POST"])
def langchain_chat_legacy():
    """
    Original chat endpoint maintained for backward compatibility
    """
    try:
        data = request.get_json()
        prompt = data.get("prompt", "")
        if not prompt:
            return jsonify({"success": False, "error": "No prompt provided"}), 400

        # Use the original simple approach
        from langchain.chat_models import ChatOpenAI
        llm = ChatOpenAI(
            openai_api_key=os.getenv("GROQ_API_KEY"),
            model_name=os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")
        )
        response = llm.predict(prompt)
        return jsonify({"success": True, "reply": response})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

# ===== NEW: Advanced Query Route =====

@langchain_bp.route("/api/langchain/query", methods=["POST"])
def advanced_query():
    """
    Advanced query endpoint with document context
    """
    try:
        data = request.get_json()
        question = data.get("question", "")
        session_id = data.get("session_id", str(uuid.uuid4()))
        include_sources = data.get("include_sources", True)
        temperature = data.get("temperature", 0.3)
        model = data.get("model", os.getenv("OPENAI_MODEL", "gpt-3.5-turbo"))
        
        if not question:
            return jsonify({"success": False, "error": "No question provided"}), 400

        result = ask_document(
            question=question,
            session_id=session_id,
            temperature=temperature,
            model=model
        )
        
        if result["success"]:
            response_data = {
                "success": True,
                "answer": result["answer"],
                "session_id": session_id,
                "model_used": result.get("model_used", model)
            }
            
            if include_sources and result.get("sources"):
                response_data["sources"] = result["sources"]
            
            return jsonify(response_data)
        else:
            return jsonify({
                "success": False,
                "error": result.get("error", "Query failed"),
                "session_id": session_id
            }), 500
            
    except Exception as e:
        return jsonify({
            "success": False, 
            "error": str(e)
        }), 500