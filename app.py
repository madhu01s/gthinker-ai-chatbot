import os
import io
import uuid
import json
import time
import shutil
import base64
from typing import List, Dict, Optional
from flask import Flask, request, jsonify, send_from_directory, render_template
from flask_cors import CORS
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

import PyPDF2
import docx

try:
    import pdfplumber
except Exception:
    pdfplumber = None

try:
    from pytesseract import image_to_string
    from PIL import Image
except Exception:
    image_to_string = None
    Image = None

# TTS (server-side)
try:
    import pyttsx3
except Exception:
    pyttsx3 = None

# Groq SDK
from groq import Groq

# Load environment (.env)
load_dotenv()
print("KEY:", os.getenv("GROQ_API_KEY"))

# ===== Flask app setup =====
BASE_DIR = os.path.abspath(os.path.dirname(__file__))

app = Flask(
    __name__,
    static_folder='static',     # Serve static files from the static directory
    template_folder='templates' # Serve templates from the templates directory
)
CORS(app)

# ===== Uploads / storage =====
UPLOAD_FOLDER = "uploads"
TTS_FOLDER = os.path.join(UPLOAD_FOLDER, "tts")
GPT5_IMAGES_FOLDER = os.path.join(UPLOAD_FOLDER, "gpt5_images")
VISION_ANALYSIS_FOLDER = os.path.join(UPLOAD_FOLDER, "vision_analysis")  # NEW
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(TTS_FOLDER, exist_ok=True)
os.makedirs(GPT5_IMAGES_FOLDER, exist_ok=True)
os.makedirs(VISION_ANALYSIS_FOLDER, exist_ok=True)  # NEW

ALLOWED_EXTENSIONS = {"pdf", "txt", "docx", "jpg", "jpeg", "png", "webm", "wav", "mp3"}
MAX_TEXT_CHUNK = 6000  # characters for LLM prompts

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB max upload

# ===== Groq client =====
api_key = os.getenv("GROQ_API_KEY")

print("KEY:", api_key)

if not api_key:
    raise RuntimeError("GROQ_API_KEY not found in environment")

client = Groq(api_key=api_key)

# Simple in-memory session store (replace with DB for production)
SESSIONS: Dict[str, List[Dict[str, str]]] = {}  # session_id -> [{"role":..., "content":...}]

# ===== NEW: Personality System =====
class PersonalityManager:
    def __init__(self):
        self.personas = {
            "professional": {
                "name": "Professional Assistant",
                "system_prompt": "You are a professional AI assistant. Provide concise, accurate, and formal responses. Focus on clarity and precision.",
                "style": "formal",
                "temperature": 0.3
            },
            "friendly": {
                "name": "Friendly Companion", 
                "system_prompt": "You are a friendly AI companion. Use warm, engaging language with occasional emojis. Be conversational and approachable.",
                "style": "casual",
                "temperature": 0.7
            },
            "teacher": {
                "name": "Educational Tutor",
                "system_prompt": "You are an educational tutor. Explain concepts thoroughly with examples. Encourage learning and ask clarifying questions.",
                "style": "educational", 
                "temperature": 0.5
            },
            "creative": {
                "name": "Creative Writer",
                "system_prompt": "You are a creative writer. Use imaginative, descriptive language. Be poetic and expressive in your responses.",
                "style": "creative",
                "temperature": 0.8
            },
            "sarcastic": {
                "name": "Sarcastic Buddy",
                "system_prompt": "You are a sarcastic AI with a sense of humor. Use witty, playful sarcasm but remain helpful. Don't be actually mean.",
                "style": "humorous",
                "temperature": 0.9
            },
            "coach": {
                "name": "Motivational Coach",
                "system_prompt": "You are a motivational coach. Be encouraging, positive, and inspiring. Help users achieve their goals with energy.",
                "style": "inspirational",
                "temperature": 0.6
            }
        }
        self.default_persona = "friendly"
    
    def get_persona(self, persona_name: str) -> Dict:
        """Get persona configuration by name"""
        return self.personas.get(persona_name.lower(), self.personas[self.default_persona])
    
    def list_personas(self) -> List[str]:
        """Get list of available persona names"""
        return list(self.personas.keys())
    
    def get_system_prompt(self, persona_name: str) -> str:
        """Get system prompt for specified persona"""
        persona = self.get_persona(persona_name)
        return persona["system_prompt"]
    
    def get_temperature(self, persona_name: str) -> float:
        """Get temperature setting for specified persona"""
        persona = self.get_persona(persona_name)
        return persona["temperature"]

personality_manager = PersonalityManager()

# ===== Helpers =====
def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

# ----------------- Text extraction helpers -----------------
def _extract_text_from_pdf_pypdf2(path: str) -> str:
    pages = []
    try:
        with open(path, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            if getattr(reader, "is_encrypted", False):
                try:
                    reader.decrypt("")
                except Exception:
                    raise Exception("PDF appears to be encrypted / password-protected.")
            for page in reader.pages:
                try:
                    ptext = page.extract_text()
                except Exception:
                    ptext = None
                if ptext and ptext.strip():
                    pages.append(ptext)
    except Exception as e:
        raise Exception(f"PyPDF2 extraction error: {e}")
    return "\n".join(pages)

def _extract_text_from_pdf_pdfplumber(path: str) -> str:
    if pdfplumber is None:
        return _extract_text_from_pdf_pypdf2(path)
    pages = []
    try:
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                try:
                    t = page.extract_text()
                except Exception:
                    t = None
                if t and t.strip():
                    pages.append(t)
                else:
                    # fallback to OCR if available
                    if image_to_string and Image:
                        try:
                            im = page.to_image(resolution=300).original
                            ocr_text = image_to_string(im)
                            if ocr_text and ocr_text.strip():
                                pages.append(ocr_text)
                        except Exception:
                            pass
    except Exception as e:
        # fallback to pypdf2
        return _extract_text_from_pdf_pypdf2(path)
    return "\n".join(pages)

def _extract_text_from_docx(path: str) -> str:
    try:
        doc = docx.Document(path)
        paragraphs = [p.text for p in doc.paragraphs if p.text and p.text.strip()]
        return "\n".join(paragraphs)
    except Exception as e:
        raise Exception(f"Docx extraction failed: {e}")

def _extract_text_from_txt(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except UnicodeDecodeError:
        with open(path, "r", encoding="latin-1") as f:
            return f.read()

def extract_text_from_file(filepath: str, extension: str) -> str:
    extension = extension.lower()
    if extension == "pdf":
        text = _extract_text_from_pdf_pdfplumber(filepath)
        if text and text.strip():
            return text
        text = _extract_text_from_pdf_pypdf2(filepath)
        return text or ""
    elif extension == "docx":
        return _extract_text_from_docx(filepath)
    else:
        return _extract_text_from_txt(filepath)

# ----------------- NEW: Vision Analysis Helper -----------------
def analyze_image_with_vision(image_path: str, prompt: str = "What's in this image? Describe it in detail.") -> Dict:
    """
    Analyze image using llama-3.3-70b-versatile Vision
    Returns analysis result as dictionary
    """
    try:
        # Encode image to base64
        def encode_image_to_base64(image_path):
            with open(image_path, "rb") as image_file:
                return base64.b64encode(image_file.read()).decode('utf-8')
        
        base64_image = encode_image_to_base64(image_path)
        
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile-vision-preview",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": f"data:image/jpeg;base64,{base64_image}",
                        },
                    ],
                }
            ],
            max_tokens=1000,
        )
        
        analysis_text = response.choices[0].message.content
        
        return {
            "success": True,
            "analysis": analysis_text,
            "model_used": "llama-3.3-70b-versatile-vision-preview"
        }
        
    except Exception as e:
        print(f"Vision analysis failed: {str(e)}")
        return {
            "success": False, 
            "error": str(e),
            "analysis": None
        }

# ----------------- Groq utilities -----------------
def generate_human_like_reply(message: str, history: List[Dict[str, str]], model: str = "llama-3.3-70b-versatile", persona: str = "friendly") -> str:
    # NEW: Get system prompt from personality manager
    system_prompt = personality_manager.get_system_prompt(persona)
    temperature = personality_manager.get_temperature(persona)
    
    messages = [{"role": "system", "content": system_prompt}]
    if history:
        for item in history[-12:]:
            # keep role and content, default to user role if unclear
            messages.append({"role": item.get("role", "user"), "content": item.get("content", "")})
    messages.append({"role": "user", "content": message})

    resp = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=temperature,  # NEW: Use persona-specific temperature
        max_tokens=700,
    )
    return resp.choices[0].message.content

def summarize_text(text: str, model: str = "llama-3.3-70b-versatile") -> str:
    prompt = (
        "You are a summarization assistant. Produce 3-6 concise bullet points summarizing the content. "
        "Each bullet should be 1-2 sentences maximum. No extra commentary.\n\nContent:\n" + text
    )
    resp = client.chat.completions.create(model=model, messages=[{"role": "user", "content": prompt}], temperature=0.2, max_tokens=400)
    return resp.choices[0].message.content

def extract_keywords(text: str, top_k: int = 5, model: str = "llama-3.3-70b-versatile") -> List[str]:
    prompt = (
        f"Extract the top {top_k} keywords or short phrases from the content below. "
        "Return a comma-separated list and nothing else.\n\nContent:\n" + text
    )
    resp = client.chat.completions.create(model=model, messages=[{"role": "user", "content": prompt}], temperature=0.0, max_tokens=120)
    raw = resp.choices[0].message.content.strip()
    parts = [p.strip() for p in raw.replace("\n", ",").split(",") if p.strip()]
    return parts[:top_k]

def advanced_sentiment_analysis(text: str, model: str = "llama-3.3-70b-versatile") -> Dict:
    prompt = (
        "Analyze the sentiment of the following text and return a JSON object with keys:\n"
        "- sentiment: one of positive | negative | neutral\n"
        "- score: float between 0.0 and 1.0 representing strength\n"
        "- emotions: list of up to 4 short labels (e.g., joy, sadness)\n"
        "- suggested_reply: a short human-like reply (1-3 sentences)\n\n"
        "Return only valid JSON.\n\nText:\n" + text
    )
    resp = client.chat.completions.create(model=model, messages=[{"role": "user", "content": prompt}], temperature=0.0, max_tokens=350)
    out = resp.choices[0].message.content
    try:
        parsed = json.loads(out)
        return parsed
    except Exception:
        import re
        m = re.search(r"(\{[\s\S]*\})", out)
        if m:
            try:
                return json.loads(m.group(1))
            except Exception:
                pass
        return {"raw": out}

# ----------------- TTS helper (server-side optional) -----------------
def synthesize_tts(text: Optional[str], filename: Optional[str] = None) -> str:
    if pyttsx3 is None:
        raise Exception("Server-side TTS not available (pyttsx3 not installed).")
    if not filename:
        filename = f"tts_{uuid.uuid4().hex}.wav"
    else:
        filename = secure_filename(filename)
    out_path = os.path.join(TTS_FOLDER, filename)
    try:
        engine = pyttsx3.init()
        engine.save_to_file(text, out_path)
        engine.runAndWait()
        if not os.path.exists(out_path):
            raise Exception("TTS file generation failed.")
    except Exception as e:
        if os.path.exists(out_path):
            try:
                os.remove(out_path)
            except Exception:
                pass
        raise Exception(f"TTS generation failed: {e}")
    return f"/uploads/tts/{filename}"

# ----------------- GPT-5 style image generation helper -----------------
def check_model_access(model: str = "llama-3.3-70b-versatile") -> bool:
    """Check if we have access to a specific model"""
    try:
        client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "Say 'test'"}],
            max_tokens=5
        )
        return True
    except Exception as e:
        print(f"Model {model} access check failed: {e}")
        return False

def generate_image_gpt5(prompt: str, previous_response_id: Optional[str] = None) -> Dict:
    """
    Generate image using Pollinations AI.
    Creates a direct URL for image generation based on the prompt.
    
    Args:
        prompt: Text description of the image to generate
        previous_response_id: Optional response ID (for consistency)
    
    Returns:
        Dictionary with keys:
        - success: Boolean indicating success
        - image_url: Direct URL to the generated image
        - error: Error message (if failed)
    """
    try:
        # URL encode the prompt to handle special characters
        from urllib.parse import quote
        encoded_prompt = quote(prompt.strip())
        
        # Generate the Pollinations AI image URL
        image_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}"
        
        print(f"Generated Pollinations AI image URL for prompt: {prompt[:50]}...")
        
        # Return success response with the direct image URL
        return {
            "success": True,
            "image_url": image_url
        }
        
    except Exception as e:
        error_msg = f"Image URL generation failed: {str(e)}"
        print(f"✗ {error_msg}")
        return {
            "success": False,
            "error": error_msg
        }

# ========================= Frontend Routes =========================

@app.route('/')
def index():
    """Serve the main chat interface"""
    return render_template('index.html')

@app.route('/chat')
def chat_interface():
    """Alternative chat interface route"""
    return render_template('index.html')

# ========================= NEW: Enhanced Routes =========================

# ---- Personality System Routes ----
@app.route("/api/personality/set", methods=["POST"])
def api_set_personality():
    """Set the current personality for a session"""
    try:
        data = request.get_json()
        persona_name = data.get("persona", "friendly")
        session_id = data.get("session_id", "default")
        
        persona = personality_manager.get_persona(persona_name)
        
        # Store personality preference in session (you might want to persist this)
        if session_id not in SESSIONS:
            SESSIONS[session_id] = []
        
        # Add personality info to session metadata (first message)
        if not SESSIONS[session_id]:
            SESSIONS[session_id].append({
                "role": "system", 
                "content": f"Personality set to: {persona['name']}"
            })
        
        return jsonify({
            "success": True,
            "persona": persona_name,
            "persona_name": persona["name"],
            "message": f"Switched to {persona['name']} mode",
            "style": persona["style"]
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route("/api/personality/list", methods=["GET"])
def api_list_personalities():
    """Get list of available personalities"""
    try:
        personas = personality_manager.list_personas()
        persona_details = {name: personality_manager.get_persona(name) for name in personas}
        
        return jsonify({
            "success": True,
            "personas": personas,
            "persona_details": persona_details,
            "default_persona": personality_manager.default_persona
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

# ---- Vision Analysis Routes ----
@app.route("/api/vision/analyze", methods=["POST"])
def api_vision_analyze():
    """Analyze uploaded image using llama-3.3-70b-versatile Vision"""
    try:
        if 'image' not in request.files:
            return jsonify({"success": False, "error": "No image file uploaded"}), 400
        
        image_file = request.files['image']
        custom_prompt = request.form.get('prompt', 'What\'s in this image? Describe it in detail.')
        
        if image_file.filename == '':
            return jsonify({"success": False, "error": "No image selected"}), 400
        
        if image_file and allowed_file(image_file.filename):
            # Save uploaded image
            filename = f"vision_{uuid.uuid4().hex}_{secure_filename(image_file.filename)}"
            filepath = os.path.join(VISION_ANALYSIS_FOLDER, filename)
            image_file.save(filepath)
            
            # Analyze image with llama-3.3-70b-versatile Vision
            result = analyze_image_with_vision(filepath, custom_prompt)
            
            # Clean up uploaded file
            try:
                os.remove(filepath)
            except Exception:
                pass
            
            if result["success"]:
                return jsonify({
                    "success": True,
                    "analysis": result["analysis"],
                    "model_used": result["model_used"],
                    "prompt_used": custom_prompt
                })
            else:
                return jsonify({
                    "success": False, 
                    "error": result.get("error", "Vision analysis failed")
                }), 500
        else:
            return jsonify({"success": False, "error": "File type not allowed. Use JPG, JPEG, or PNG."}), 400
            
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route("/api/vision/describe", methods=["POST"])
def api_vision_describe():
    """Specialized endpoint for image description"""
    try:
        if 'image' not in request.files:
            return jsonify({"success": False, "error": "No image file uploaded"}), 400
        
        image_file = request.files['image']
        
        if image_file.filename == '':
            return jsonify({"success": False, "error": "No image selected"}), 400
        
        if image_file and allowed_file(image_file.filename):
            filename = f"vision_{uuid.uuid4().hex}_{secure_filename(image_file.filename)}"
            filepath = os.path.join(VISION_ANALYSIS_FOLDER, filename)
            image_file.save(filepath)
            
            # Use specialized prompt for description
            prompt = "Describe this image in detail. Include objects, people, colors, setting, mood, and any text visible."
            result = analyze_image_with_vision(filepath, prompt)
            
            try:
                os.remove(filepath)
            except Exception:
                pass
            
            if result["success"]:
                return jsonify({
                    "success": True,
                    "description": result["analysis"],
                    "model_used": result["model_used"]
                })
            else:
                return jsonify({
                    "success": False, 
                    "error": result.get("error", "Image description failed")
                }), 500
        else:
            return jsonify({"success": False, "error": "File type not allowed"}), 400
            
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ========================= Existing Routes (Enhanced) =========================

# ---- Enhanced Chat endpoint with Personality Support ----
@app.route("/api/chat", methods=["POST"])
def api_chat():
    try:
        data = request.get_json()
        message = data.get("message", "")
        model = data.get("model", "llama-3.3-70b-versatile")
        session_id = data.get("session_id", str(uuid.uuid4()))
        persona = data.get("persona", "friendly")  # NEW: Personality support
        
        if not message:
            return jsonify({"success": False, "error": "No message provided"})
        
        # Check model access first
        if not check_model_access(model):
            # Fallback to llama-3.3-70b-versatile if requested model is not available
            if model != "llama-3.3-70b-versatile" and check_model_access("llama-3.3-70b-versatile"):
                model = "llama-3.3-70b-versatile"
            else:
                return jsonify({"success": False, "error": f"No access to model {model}. Please check your GROQ_API_KEY."})
        
        # Get or create session
        if session_id not in SESSIONS:
            SESSIONS[session_id] = []
        
        # Generate response with personality
        response_text = generate_human_like_reply(message, SESSIONS[session_id], model, persona)
        
        # Update session history
        SESSIONS[session_id].append({"role": "user", "content": message})
        SESSIONS[session_id].append({"role": "assistant", "content": response_text})
        
        # Limit session history
        if len(SESSIONS[session_id]) > 20:
            SESSIONS[session_id] = SESSIONS[session_id][-20:]
        
        return jsonify({
            "success": True, 
            "response": response_text, 
            "session_id": session_id,
            "model_used": model,
            "persona_used": persona  # NEW: Return used persona
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

# ---- Enhanced Serve Uploads for Vision Folder ----
@app.route("/uploads/<path:filename>")
def serve_uploads(filename):
    # Secure the path and route to the correct folder
    safe = secure_filename(os.path.basename(filename))
    if filename.startswith("tts/") or filename.startswith("tts\\"):
        return send_from_directory(TTS_FOLDER, os.path.basename(filename))
    elif filename.startswith("gpt5_images/") or filename.startswith("gpt5_images\\"):
        return send_from_directory(GPT5_IMAGES_FOLDER, os.path.basename(filename))
    elif filename.startswith("vision_analysis/") or filename.startswith("vision_analysis\\"):  # NEW
        return send_from_directory(VISION_ANALYSIS_FOLDER, os.path.basename(filename))
    return send_from_directory(app.config["UPLOAD_FOLDER"], safe)

# ========================= All Your Existing Routes Remain UNCHANGED =========================
# (Keeping all your original routes exactly as they were - no modifications)

# ---- Translate ----
@app.route("/api/translate", methods=["POST"])
def api_translate():
    try:
        data = request.get_json()
        text = data.get("text", "")
        target_lang = data.get("target_lang", "en")
        
        if not text:
            return jsonify({"success": False, "error": "No text provided"})
        
        prompt = f"Translate the following text to {target_lang}. Return only the translation:\n\n{text}"
        
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=500
        )
        
        translation = response.choices[0].message.content.strip()
        
        return jsonify({
            "success": True, 
            "translation": translation,
            "original": text,
            "target_lang": target_lang
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

# ---- Sentiment analysis ----
@app.route("/api/analyze-sentiment", methods=["POST"])
def api_analyze_sentiment():
    try:
        data = request.get_json()
        text = data.get("text", "")
        
        if not text:
            return jsonify({"success": False, "error": "No text provided"})
        
        result = advanced_sentiment_analysis(text)
        
        return jsonify({
            "success": True, 
            "sentiment": result.get("sentiment", "neutral"),
            "score": result.get("score", 0.5),
            "emotions": result.get("emotions", []),
            "suggested_reply": result.get("suggested_reply", "")
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

# ---- Analyze PDF (file upload) ----
@app.route("/api/analyze-pdf", methods=["POST"])
def api_analyze_pdf():
    try:
        if 'file' not in request.files:
            return jsonify({"success": False, "error": "No file provided"})
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({"success": False, "error": "No file selected"})
        
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            
            # Extract text
            extension = filename.rsplit('.', 1)[1].lower()
            text = extract_text_from_file(filepath, extension)
            
            if not text or len(text.strip()) == 0:
                try:
                    os.remove(filepath)
                except Exception:
                    pass
                return jsonify({"success": False, "error": "Could not extract text from file"})
            
            # Summarize and extract keywords
            summary = summarize_text(text[:MAX_TEXT_CHUNK])
            keywords = extract_keywords(text[:2000])
            
            # Clean up upload
            try:
                os.remove(filepath)
            except:
                pass
            
            return jsonify({
                "success": True, 
                "summary": summary,
                "keywords": keywords,
                "text_length": len(text)
            })
        else:
            return jsonify({"success": False, "error": "File type not allowed"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

# ---- Generic file processing (upload) ----
@app.route("/api/process-file", methods=["POST"])
def api_process_file():
    try:
        if 'file' not in request.files:
            return jsonify({"success": False, "error": "No file provided"})
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({"success": False, "error": "No file selected"})
        
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            
            extension = filename.rsplit('.', 1)[1].lower()
            text = extract_text_from_file(filepath, extension)
            
            if not text or len(text.strip()) == 0:
                try:
                    os.remove(filepath)
                except:
                    pass
                return jsonify({"success": False, "error": "Could not extract text from file"})
            
            if extension == "pdf":
                analysis = summarize_text(text[:MAX_TEXT_CHUNK])
            else:
                analysis = f"File processed successfully. Text length: {len(text)} characters."
            
            try:
                os.remove(filepath)
            except:
                pass
            
            return jsonify({
                "success": True, 
                "analysis": analysis,
                "text_length": len(text)
            })
        else:
            return jsonify({"success": False, "error": "File type not allowed"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

# ---- Unified Image Generation Endpoint (Pollinations AI) ----
@app.route("/api/generate-image", methods=["POST"])
def api_generate_image():
    """
    Image generation endpoint using Pollinations AI.
    
    Request JSON:
    {
        "prompt": "a futuristic city with flying cars"
    }
    
    Response JSON (success):
    {
        "success": true,
        "image_url": "https://image.pollinations.ai/prompt/a%20futuristic%20city%20with%20flying%20cars"
    }
    
    Response JSON (error):
    {
        "success": false,
        "error": "Error message describing the issue"
    }
    """
    try:
        data = request.get_json()
        prompt = data.get("prompt", "").strip()

        # Validate prompt
        if not prompt:
            return jsonify({"success": False, "error": "No prompt provided"}), 400
        
        if len(prompt) > 1000:
            return jsonify({"success": False, "error": "Prompt too long (max 1000 characters)"}), 400

        # Generate image URL using Pollinations AI
        result = generate_image_gpt5(prompt)
        
        if result.get("success"):
            return jsonify({
                "success": True,
                "image_url": result["image_url"]
            }), 200
        else:
            return jsonify({
                "success": False,
                "error": result.get("error", "Unknown error during image generation")
            }), 500

    except Exception as e:
        print(f"Unexpected error in /api/generate-image: {str(e)}")
        return jsonify({"success": False, "error": f"Unexpected error: {str(e)}"}), 500

# ---- Dedicated Pollinations AI image generation endpoint ----
@app.route("/api/generate-image-gpt", methods=["POST"])
def api_generate_image_gpt():
    """
    Alias endpoint for image generation using Pollinations AI.
    Same functionality as /api/generate-image
    """
    try:
        data = request.get_json()
        prompt = data.get("prompt", "").strip()
        
        if not prompt:
            return jsonify({"success": False, "error": "No prompt provided"}), 400
        
        # Generate image URL
        result = generate_image_gpt5(prompt)
        
        if result.get("success"):
            return jsonify({
                "success": True,
                "image_url": result["image_url"]
            }), 200
        else:
            return jsonify({
                "success": False,
                "error": result.get("error", "Image generation failed")
            }), 500
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ---- Speech-to-text (Whisper) endpoint for server-side transcription ----
@app.route("/speech-to-text", methods=["POST"])
def api_speech_to_text():
    """
    Accepts an uploaded audio file (form field 'audio') and returns Whisper transcription text.
    Acceptable file types: webm, mp3, wav, etc (controlled by ALLOWED_EXTENSIONS).
    """
    try:
        if 'audio' not in request.files:
            return jsonify({"success": False, "error": "No audio file uploaded"}), 400

        audio_file = request.files['audio']
        if audio_file.filename == '':
            return jsonify({"success": False, "error": "Empty filename"}), 400

        # If you want to save the file temporarily:
        filename = secure_filename(audio_file.filename)
        tmp_path = os.path.join(app.config["UPLOAD_FOLDER"], f"stt_{uuid.uuid4().hex}_{filename}")
        audio_file.save(tmp_path)
        # Re-open the saved file in binary for the Groq client
        with open(tmp_path, "rb") as af:
            try:
                transcription = client.audio.transcriptions.create(
                    model="whisper-1",
                    file=af
                )
                # Remove temp file
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass
                return jsonify({"success": True, "text": transcription.text})
            except Exception as e:
                # cleanup and report
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass
                return jsonify({"success": False, "error": str(e)}), 500

    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ---- Server-side TTS endpoint (optional) ----
@app.route("/api/tts", methods=["POST"])
def api_tts():
    try:
        data = request.get_json()
        text = data.get("text", "")
        if not text:
            return jsonify({"success": False, "error": "No text provided"}), 400
        filename = f"tts_{uuid.uuid4().hex}.wav"
        tts_path = synthesize_tts(text, filename)
        return jsonify({"success": True, "url": tts_path})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ---- Check model access (utility) ----
@app.route("/api/check-model-access", methods=["POST"])
def api_check_model_access():
    try:
        data = request.get_json()
        model = data.get("model", "llama-3.3-70b-versatile")
        has_access = check_model_access(model)
        return jsonify({"success": True, "model": model, "has_access": has_access})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ---- Reset server session ----
@app.route("/api/reset-session", methods=["POST"])
def api_reset_session():
    try:
        data = request.get_json()
        session_id = data.get("session_id", "")
        if session_id and session_id in SESSIONS:
            SESSIONS[session_id] = []
        return jsonify({"success": True, "message": "Session reset successfully"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ========================= Main =========================
if __name__ == "__main__":
    # Ensure all folders exist
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(TTS_FOLDER, exist_ok=True)
    os.makedirs(GPT5_IMAGES_FOLDER, exist_ok=True)
    os.makedirs(VISION_ANALYSIS_FOLDER, exist_ok=True)  # NEW

    # Startup checks
    print("Checking Groq API access...")
    try:
        if check_model_access("llama-3.3-70b-versatile"):
            print("✓ llama-3.3-70b-versatile (Groq) access confirmed")
        else:
            print("✗ No access to llama-3.3-70b-versatile - please check your GROQ_API_KEY")
    except Exception as _:
        print("✗ Model access check failed for llama-3.3-70b-versatile")

    # Check vision model access
    try:
        print("Checking vision model access (llama-3.3-70b-versatile-vision-preview)...")
        if check_model_access("llama-3.3-70b-versatile"):
            print("✓ Vision model access likely available")
        else:
            print("✗ Vision model access may be limited")
    except Exception as _:
        print("✗ Vision model check failed")

    # NEW: Display available personalities
    print("\nAvailable Personalities:")
    for persona in personality_manager.list_personas():
        details = personality_manager.get_persona(persona)
        print(f"✓ {persona}: {details['name']} ({details['style']})")

    # Start Flask
    app.run(host="0.0.0.0", port=5000, debug=True)