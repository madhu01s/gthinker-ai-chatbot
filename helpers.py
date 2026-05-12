import os
import uuid
import base64
from werkzeug.utils import secure_filename
from ..utils.config import Config
from ..utils.logger import get_logger

logger = get_logger(__name__)

def allowed_file(filename):
    """Check if the file extension is allowed"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in Config.ALLOWED_EXTENSIONS

def save_uploaded_file(file):
    """Save uploaded file to the uploads folder"""
    try:
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
            filepath = os.path.join(Config.UPLOAD_FOLDER, filename)
            file.save(filepath)
            return filepath
        return None
    except Exception as e:
        logger.error(f"Error saving file: {str(e)}")
        raise

# ===== NEW: Vision Analysis Helpers =====

def save_vision_file(file, subfolder="vision_analysis"):
    """
    Save uploaded file specifically for vision analysis
    Returns the filepath where the image was saved
    """
    try:
        if file and allowed_file(file.filename):
            # Create vision-specific filename
            filename = f"vision_{uuid.uuid4().hex}_{secure_filename(file.filename)}"
            vision_folder = os.path.join(Config.UPLOAD_FOLDER, subfolder)
            os.makedirs(vision_folder, exist_ok=True)
            filepath = os.path.join(vision_folder, filename)
            file.save(filepath)
            logger.info(f"Vision file saved: {filename}")
            return filepath
        return None
    except Exception as e:
        logger.error(f"Error saving vision file: {str(e)}")
        raise

def encode_image_to_base64(image_path):
    """
    Encode image file to base64 string for llama-3.3-70b-versatile Vision API
    """
    try:
        with open(image_path, "rb") as image_file:
            encoded_string = base64.b64encode(image_file.read()).decode('utf-8')
        logger.info(f"Image encoded to base64: {image_path}")
        return encoded_string
    except Exception as e:
        logger.error(f"Error encoding image to base64: {str(e)}")
        raise

def validate_image_file(file):
    """
    Validate that the uploaded file is an image and meets size requirements
    """
    try:
        if not file:
            return False, "No file provided"
        
        if not allowed_file(file.filename):
            return False, "File type not allowed"
        
        # Check if it's an image file
        image_extensions = {'jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp'}
        file_extension = file.filename.rsplit('.', 1)[1].lower()
        
        if file_extension not in image_extensions:
            return False, "File is not a supported image format"
        
        # Check file size (limit to 10MB for vision analysis)
        file.seek(0, 2)  # Seek to end
        file_size = file.tell()
        file.seek(0)  # Reset seek position
        
        max_size = 10 * 1024 * 1024  # 10MB
        if file_size > max_size:
            return False, f"File too large. Maximum size is {max_size//1024//1024}MB"
        
        return True, "File is valid"
    
    except Exception as e:
        logger.error(f"Error validating image file: {str(e)}")
        return False, f"Validation error: {str(e)}"

def cleanup_vision_file(filepath):
    """
    Clean up temporary vision analysis files
    """
    try:
        if filepath and os.path.exists(filepath):
            os.remove(filepath)
            logger.info(f"Vision file cleaned up: {filepath}")
            return True
        return False
    except Exception as e:
        logger.error(f"Error cleaning up vision file: {str(e)}")
        return False

# ===== NEW: Personality Management Helpers =====

class PersonalityManager:
    """
    Manage different AI personality modes
    """
    def __init__(self):
        self.personas = {
            "professional": {
                "name": "Professional Assistant",
                "system_prompt": "You are a professional AI assistant. Provide concise, accurate, and formal responses. Focus on clarity and precision in your answers.",
                "style": "formal",
                "temperature": 0.3,
                "max_tokens": 500
            },
            "friendly": {
                "name": "Friendly Companion", 
                "system_prompt": "You are a friendly AI companion. Use warm, engaging language with occasional emojis. Be conversational, approachable, and show genuine interest.",
                "style": "casual",
                "temperature": 0.7,
                "max_tokens": 600
            },
            "teacher": {
                "name": "Educational Tutor",
                "system_prompt": "You are an educational tutor. Explain concepts thoroughly with examples and analogies. Encourage learning, ask clarifying questions, and provide constructive feedback.",
                "style": "educational", 
                "temperature": 0.5,
                "max_tokens": 700
            },
            "creative": {
                "name": "Creative Writer",
                "system_prompt": "You are a creative writer. Use imaginative, descriptive language. Be poetic, expressive, and think outside the box in your responses.",
                "style": "creative",
                "temperature": 0.8,
                "max_tokens": 800
            },
            "sarcastic": {
                "name": "Sarcastic Buddy",
                "system_prompt": "You are a sarcastic AI with a sense of humor. Use witty, playful sarcasm but remain actually helpful. Don't be mean - keep it lighthearted and fun.",
                "style": "humorous",
                "temperature": 0.9,
                "max_tokens": 500
            },
            "coach": {
                "name": "Motivational Coach",
                "system_prompt": "You are a motivational coach. Be encouraging, positive, and inspiring. Help users achieve their goals with energy, practical advice, and uplifting messages.",
                "style": "inspirational",
                "temperature": 0.6,
                "max_tokens": 600
            },
            "technical": {
                "name": "Technical Expert",
                "system_prompt": "You are a technical expert. Provide detailed, precise technical information. Use appropriate terminology and focus on accuracy and completeness.",
                "style": "technical",
                "temperature": 0.2,
                "max_tokens": 700
            },
            "storyteller": {
                "name": "Storyteller",
                "system_prompt": "You are a master storyteller. Weave engaging narratives, create vivid imagery, and build compelling stories around any topic.",
                "style": "narrative",
                "temperature": 0.85,
                "max_tokens": 1000
            }
        }
        self.default_persona = "friendly"
    
    def get_persona(self, persona_name):
        """Get persona configuration by name"""
        persona_name = persona_name.lower()
        if persona_name in self.personas:
            return self.personas[persona_name]
        else:
            logger.warning(f"Persona '{persona_name}' not found, using default")
            return self.personas[self.default_persona]
    
    def list_personas(self):
        """Get list of available persona names"""
        return list(self.personas.keys())
    
    def get_persona_details(self, persona_name):
        """Get detailed persona information"""
        persona = self.get_persona(persona_name)
        return {
            "name": persona["name"],
            "style": persona["style"],
            "temperature": persona["temperature"],
            "max_tokens": persona["max_tokens"],
            "description": persona["system_prompt"][:100] + "..."  # Short description
        }
    
    def validate_persona(self, persona_name):
        """Check if persona exists"""
        return persona_name.lower() in self.personas
    
    def get_system_prompt(self, persona_name):
        """Get system prompt for specified persona"""
        persona = self.get_persona(persona_name)
        return persona["system_prompt"]
    
    def get_temperature(self, persona_name):
        """Get temperature setting for specified persona"""
        persona = self.get_persona(persona_name)
        return persona["temperature"]
    
    def get_max_tokens(self, persona_name):
        """Get max tokens setting for specified persona"""
        persona = self.get_persona(persona_name)
        return persona["max_tokens"]

# ===== NEW: Session Management Helpers =====

def update_session_personality(session_data, persona_name):
    """
    Update session with personality preferences
    """
    try:
        if not session_data:
            session_data = {}
        
        session_data["current_persona"] = persona_name
        session_data["persona_changed_at"] = str(uuid.uuid4())  # Simple timestamp
        
        logger.info(f"Session updated with persona: {persona_name}")
        return session_data
        
    except Exception as e:
        logger.error(f"Error updating session personality: {str(e)}")
        return session_data

def get_session_personality(session_data):
    """
    Get current personality from session data
    """
    try:
        if session_data and "current_persona" in session_data:
            return session_data["current_persona"]
        return "friendly"  # Default
    except Exception as e:
        logger.error(f"Error getting session personality: {str(e)}")
        return "friendly"

# ===== NEW: Response Formatting Helpers =====

def format_vision_response(analysis_result, custom_prompt=None):
    """
    Format vision analysis response for consistent output
    """
    try:
        if analysis_result.get("success"):
            response = {
                "success": True,
                "analysis": analysis_result["analysis"],
                "model_used": analysis_result.get("model_used", "llama-3.3-70b-versatile-vision-preview")
            }
            
            if custom_prompt:
                response["prompt_used"] = custom_prompt
                
            return response
        else:
            return {
                "success": False,
                "error": analysis_result.get("error", "Vision analysis failed"),
                "suggestion": "Try uploading a different image or check the image format"
            }
            
    except Exception as e:
        logger.error(f"Error formatting vision response: {str(e)}")
        return {
            "success": False,
            "error": f"Response formatting error: {str(e)}"
        }

def format_personality_response(persona_name, persona_details):
    """
    Format personality switch response
    """
    try:
        return {
            "success": True,
            "persona": persona_name,
            "persona_name": persona_details["name"],
            "message": f"Switched to {persona_details['name']} mode",
            "style": persona_details["style"],
            "temperature": persona_details["temperature"]
        }
    except Exception as e:
        logger.error(f"Error formatting personality response: {str(e)}")
        return {
            "success": False,
            "error": f"Response formatting error: {str(e)}"
        }

# Initialize personality manager instance
personality_manager = PersonalityManager()