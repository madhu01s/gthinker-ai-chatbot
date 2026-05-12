# backend/routes_pdf.py
from flask import Blueprint, request, jsonify
from .langchain_setup import (
    ingest_document, 
    ask_document, 
    summarize_document,
    extract_key_concepts,
    get_ingested_documents,
    clear_documents,
    ingest_pdf  # Backward compatibility
)
import os
import tempfile
import uuid

pdf_bp = Blueprint("pdf_bp", __name__)

# ===== Enhanced PDF Ingestion Route =====

@pdf_bp.route("/api/pdf/ingest", methods=["POST"])
def pdf_ingest():
    """
    Enhanced PDF ingestion with session support and better error handling
    """
    try:
        if "files" not in request.files:
            return jsonify({"success": False, "error": "No files uploaded"}), 400

        files = request.files.getlist("files")
        session_id = request.form.get('session_id', str(uuid.uuid4()))
        
        if not files or all(f.filename == '' for f in files):
            return jsonify({"success": False, "error": "No files selected"}), 400

        ingestion_results = []
        temp_files = []
        
        for f in files:
            if f.filename == '':
                continue
                
            # Validate PDF file
            if not f.filename.lower().endswith('.pdf'):
                ingestion_results.append({
                    "filename": f.filename,
                    "success": False,
                    "error": "Not a PDF file"
                })
                continue
            
            try:
                # Save file temporarily
                tmp_path = os.path.join(tempfile.gettempdir(), f"pdf_{uuid.uuid4().hex}_{f.filename}")
                f.save(tmp_path)
                temp_files.append(tmp_path)
                
                # Ingest PDF using enhanced system
                result = ingest_document(tmp_path, "pdf", session_id)
                
                if result["success"]:
                    ingestion_results.append({
                        "filename": f.filename,
                        "success": True,
                        "document_id": result["document_id"],
                        "chunks_processed": result["chunks_processed"]
                    })
                else:
                    ingestion_results.append({
                        "filename": f.filename,
                        "success": False,
                        "error": result.get("error", "Ingestion failed")
                    })
                    
            except Exception as e:
                ingestion_results.append({
                    "filename": f.filename,
                    "success": False,
                    "error": str(e)
                })
        
        # Clean up temp files
        for tmp_path in temp_files:
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except:
                pass
        
        # Check if any files were successfully processed
        successful_ingestions = [r for r in ingestion_results if r["success"]]
        
        if successful_ingestions:
            return jsonify({
                "success": True,
                "message": f"Processed {len(successful_ingestions)} PDF(s)",
                "session_id": session_id,
                "results": ingestion_results,
                "total_processed": len(successful_ingestions),
                "total_failed": len(ingestion_results) - len(successful_ingestions)
            })
        else:
            return jsonify({
                "success": False,
                "error": "No PDFs were successfully processed",
                "session_id": session_id,
                "results": ingestion_results
            }), 400
            
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ===== Enhanced PDF Query Route =====

@pdf_bp.route("/api/pdf/query", methods=["POST"])
def pdf_query():
    """
    Enhanced PDF query with session support and source tracking
    """
    try:
        data = request.get_json()
        question = data.get("question", "")
        session_id = data.get("session_id", "default")
        include_sources = data.get("include_sources", True)
        temperature = data.get("temperature", 0.3)
        model = data.get("model", os.getenv("OPENAI_MODEL", "gpt-3.5-turbo"))
        
        if not question:
            return jsonify({"success": False, "error": "No question provided"}), 400

        # Use enhanced ask_document function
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
            
            # Include sources if requested and available
            if include_sources and result.get("sources"):
                response_data["sources"] = result["sources"]
                response_data["source_count"] = len(result["sources"])
            
            return jsonify(response_data)
        else:
            return jsonify({
                "success": False,
                "error": result.get("error", "PDF query failed"),
                "session_id": session_id
            }), 500
            
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ===== NEW: PDF Analysis Routes =====

@pdf_bp.route("/api/pdf/summarize", methods=["POST"])
def pdf_summarize():
    """
    Generate comprehensive summary of ingested PDFs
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
                "error": result.get("error", "PDF summarization failed"),
                "session_id": session_id
            }), 500
            
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@pdf_bp.route("/api/pdf/concepts", methods=["POST"])
def pdf_extract_concepts():
    """
    Extract key concepts and topics from PDFs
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
        return jsonify({"success": False, "error": str(e)}), 500

# ===== NEW: PDF Management Routes =====

@pdf_bp.route("/api/pdf/documents", methods=["GET"])
def list_pdf_documents():
    """
    List all ingested PDF documents for a session
    """
    try:
        session_id = request.args.get('session_id', 'default')
        
        documents = get_ingested_documents(session_id)
        pdf_documents = [doc for doc in documents if doc["file_type"] == "pdf"]
        
        return jsonify({
            "success": True,
            "documents": pdf_documents,
            "session_id": session_id,
            "pdf_count": len(pdf_documents),
            "total_count": len(documents)
        })
        
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@pdf_bp.route("/api/pdf/clear", methods=["POST"])
def clear_pdf_documents():
    """
    Clear all PDF documents for a session
    """
    try:
        data = request.get_json()
        session_id = data.get("session_id", "default")
        
        cleared_count = clear_documents(session_id)
        
        return jsonify({
            "success": True,
            "message": f"Cleared {cleared_count} documents from session",
            "session_id": session_id,
            "documents_cleared": cleared_count
        })
        
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@pdf_bp.route("/api/pdf/info", methods=["GET"])
def pdf_session_info():
    """
    Get information about PDFs in a session
    """
    try:
        session_id = request.args.get('session_id', 'default')
        
        documents = get_ingested_documents(session_id)
        pdf_documents = [doc for doc in documents if doc["file_type"] == "pdf"]
        
        total_chunks = sum(doc["chunk_count"] for doc in pdf_documents)
        total_size_estimate = total_chunks * 1000  # Rough estimate
        
        return jsonify({
            "success": True,
            "session_id": session_id,
            "pdf_count": len(pdf_documents),
            "total_chunks": total_chunks,
            "estimated_text_size": f"{total_size_estimate:,} characters",
            "documents": pdf_documents
        })
        
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ===== NEW: Batch PDF Processing =====

@pdf_bp.route("/api/pdf/batch/query", methods=["POST"])
def batch_pdf_query():
    """
    Ask multiple questions to PDFs in one request
    """
    try:
        data = request.get_json()
        questions = data.get("questions", [])
        session_id = data.get("session_id", "default")
        
        if not questions:
            return jsonify({"success": False, "error": "No questions provided"}), 400
        
        if not isinstance(questions, list):
            return jsonify({"success": False, "error": "Questions must be a list"}), 400
        
        if len(questions) > 10:
            return jsonify({"success": False, "error": "Maximum 10 questions per batch"}), 400
        
        results = []
        for i, question in enumerate(questions):
            if not question.strip():
                results.append({
                    "question": question,
                    "success": False,
                    "error": "Empty question"
                })
                continue
                
            result = ask_document(question, session_id)
            results.append({
                "question": question,
                "success": result["success"],
                "answer": result.get("answer"),
                "error": result.get("error")
            })
        
        return jsonify({
            "success": True,
            "session_id": session_id,
            "results": results,
            "total_questions": len(questions),
            "successful_answers": len([r for r in results if r["success"]])
        })
        
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ===== Backward Compatibility Routes =====

@pdf_bp.route("/api/pdf/ingest/legacy", methods=["POST"])
def pdf_ingest_legacy():
    """
    Original PDF ingestion endpoint maintained for backward compatibility
    """
    try:
        if "files" not in request.files:
            return jsonify({"success": False, "error": "No files uploaded"}), 400

        files = request.files.getlist("files")
        for f in files:
            tmp_path = os.path.join(tempfile.gettempdir(), f.filename)
            f.save(tmp_path)
            ingest_pdf(tmp_path)  # Original function

        return jsonify({"success": True, "message": "PDFs ingested"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@pdf_bp.route("/api/pdf/query/legacy", methods=["POST"])
def pdf_query_legacy():
    """
    Original PDF query endpoint maintained for backward compatibility
    """
    try:
        data = request.get_json()
        question = data.get("question", "")
        if not question:
            return jsonify({"success": False, "error": "No question provided"}), 400

        answer = ask_pdf(question)  # Original function
        return jsonify({"success": True, "answer": answer})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

# ===== NEW: Health Check Route =====

@pdf_bp.route("/api/pdf/health", methods=["GET"])
def pdf_health_check():
    """
    Health check for PDF processing system
    """
    try:
        from .langchain_setup import get_system_status
        
        status = get_system_status()
        
        return jsonify({
            "success": True,
            "status": "healthy",
            "vectorstore_initialized": status["vectorstore_initialized"],
            "active_sessions": status["active_sessions"],
            "total_documents": status["total_documents"]
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "status": "unhealthy", 
            "error": str(e)
        }), 500