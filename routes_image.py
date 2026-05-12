# backend/routes_image.py
from flask import Blueprint, request, jsonify
import openai
import os
import base64
import uuid
from datetime import datetime
from werkzeug.utils import secure_filename

image_bp = Blueprint("image_bp", __name__)

# ===== Enhanced Directory Configuration =====
BASE_DIR = os.path.join(os.getcwd(), "generated_images")
GENERATED_DIR = BASE_DIR
VARIATIONS_DIR = os.path.join(BASE_DIR, "variations")
EDITS_DIR = os.path.join(BASE_DIR, "edits")

# Create all directories
for directory in [GENERATED_DIR, VARIATIONS_DIR, EDITS_DIR]:
    os.makedirs(directory, exist_ok=True)

# ===== Configuration =====
ALLOWED_SIZES = {
    "dall-e-3": ["1024x1024", "1792x1024", "1024x1792"],
    "dall-e-2": ["256x256", "512x512", "1024x1024"]
}

DEFAULT_SETTINGS = {
    "model": "dall-e-3",
    "size": "1024x1024",
    "quality": "standard",
    "style": "vivid"
}

# ===== Helper Functions =====

def validate_image_request(data):
    """Validate image generation request parameters"""
    errors = []
    
    prompt = data.get("prompt", "").strip()
    if not prompt:
        errors.append("No prompt provided")
    elif len(prompt) > 4000:
        errors.append("Prompt too long (max 4000 characters)")
    
    model = data.get("model", DEFAULT_SETTINGS["model"])
    if model not in ["dall-e-2", "dall-e-3"]:
        errors.append("Invalid model. Use 'dall-e-2' or 'dall-e-3'")
    
    size = data.get("size", DEFAULT_SETTINGS["size"])
    if size not in ALLOWED_SIZES.get(model, []):
        errors.append(f"Invalid size for {model}. Allowed: {ALLOWED_SIZES.get(model, [])}")
    
    quality = data.get("quality", DEFAULT_SETTINGS["quality"])
    if model == "dall-e-3" and quality not in ["standard", "hd"]:
        errors.append("Quality must be 'standard' or 'hd' for DALL-E 3")
    
    style = data.get("style", DEFAULT_SETTINGS["style"])
    if model == "dall-e-3" and style not in ["vivid", "natural"]:
        errors.append("Style must be 'vivid' or 'natural' for DALL-E 3")
    
    return errors, {
        "prompt": prompt,
        "model": model,
        "size": size,
        "quality": quality,
        "style": style
    }

def save_image_b64(b64_data, subfolder="", filename_prefix="image"):
    """Save base64 image data to file and return file path"""
    try:
        # Generate secure filename
        filename = f"{filename_prefix}_{uuid.uuid4().hex}.png"
        
        # Determine directory
        if subfolder:
            directory = os.path.join(GENERATED_DIR, subfolder)
            os.makedirs(directory, exist_ok=True)
        else:
            directory = GENERATED_DIR
        
        filepath = os.path.join(directory, filename)
        
        # Decode and save
        img_bytes = base64.b64decode(b64_data)
        with open(filepath, "wb") as f:
            f.write(img_bytes)
        
        # Return relative path for download
        if subfolder:
            return f"/download/image/{filename}"  # This will need proper routing
        else:
            return f"/download/image/{filename}"
            
    except Exception as e:
        raise Exception(f"Failed to save image: {str(e)}")

def get_client():
    """Get OpenAI client with error handling"""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise Exception("OpenAI API key not configured")
    return openai.OpenAI(api_key=api_key)

def generate_image_with_fallback(prompt, model, size, quality, style):
    """Generate image with automatic fallback logic"""
    client = get_client()
    
    try:
        if model == "dall-e-3":
            response = client.images.generate(
                model=model,
                prompt=prompt,
                size=size,
                quality=quality,
                style=style,
                n=1,
                response_format="b64_json"
            )
        else:  # dall-e-2
            response = client.images.generate(
                model=model,
                prompt=prompt,
                size=size,
                n=1,
                response_format="b64_json"
            )
        
        return response
        
    except openai.BadRequestError as e:
        # Handle content policy violations
        if "content_policy" in str(e).lower():
            raise Exception("Prompt violates content policy. Please try a different prompt.")
        else:
            raise e
    except openai.RateLimitError:
        raise Exception("Rate limit exceeded. Please try again later.")
    except openai.APIConnectionError:
        raise Exception("Network error. Please check your connection and try again.")
    except openai.APIError as e:
        # Fallback to DALL-E 2 if DALL-E 3 fails
        if model == "dall-e-3":
            print(f"DALL-E 3 failed, falling back to DALL-E 2: {str(e)}")
            return generate_image_with_fallback(
                prompt, "dall-e-2", "1024x1024", "standard", "vivid"
            )
        else:
            raise e

# ===== Enhanced Image Generation Route =====

@image_bp.route("/api/image/generate", methods=["POST"])
def image_generate():
    """
    Enhanced image generation endpoint with support for:
    - DALL-E 3 and DALL-E 2
    - Multiple sizes and qualities
    - Automatic fallback
    - Better error handling
    """
    try:
        data = request.get_json()
        
        # Validate request
        errors, params = validate_image_request(data)
        if errors:
            return jsonify({
                "success": False, 
                "error": "; ".join(errors)
            }), 400
        
        # Generate image
        response = generate_image_with_fallback(
            params["prompt"],
            params["model"],
            params["size"],
            params["quality"],
            params["style"]
        )
        
        # Save image
        img_b64 = response.data[0].b64_json
        download_path = save_image_b64(img_b64, filename_prefix=params["model"])
        
        # Return success response
        return jsonify({
            "success": True, 
            "path": download_path,
            "model_used": params["model"],
            "size": params["size"],
            "quality": params.get("quality"),
            "style": params.get("style"),
            "prompt_length": len(params["prompt"]),
            "timestamp": datetime.now().isoformat()
        })
        
    except Exception as e:
        return jsonify({
            "success": False, 
            "error": str(e)
        }), 500

# ===== NEW: Image Variation Route =====

@image_bp.route("/api/image/variation", methods=["POST"])
def image_variation():
    """
    Create variations of an existing image
    """
    try:
        if 'image' not in request.files:
            return jsonify({"success": False, "error": "No image file provided"}), 400
        
        image_file = request.files['image']
        if image_file.filename == '':
            return jsonify({"success": False, "error": "No image selected"}), 400
        
        data = request.form
        n = int(data.get("n", 1))
        size = data.get("size", "1024x1024")
        
        if n < 1 or n > 4:
            return jsonify({"success": False, "error": "Number of variations must be between 1 and 4"}), 400
        
        if size not in ALLOWED_SIZES["dall-e-2"]:
            return jsonify({"success": False, "error": f"Invalid size. Allowed: {ALLOWED_SIZES['dall-e-2']}"}), 400
        
        client = get_client()
        
        response = client.images.create_variation(
            image=image_file,
            n=n,
            size=size,
            response_format="b64_json"
        )
        
        # Save all variations
        variation_paths = []
        for i, img_data in enumerate(response.data):
            download_path = save_image_b64(
                img_data.b64_json, 
                "variations", 
                f"variation_{i+1}"
            )
            variation_paths.append(download_path)
        
        return jsonify({
            "success": True,
            "variations": variation_paths,
            "count": len(variation_paths),
            "size": size
        })
        
    except Exception as e:
        return jsonify({
            "success": False, 
            "error": str(e)
        }), 500

# ===== NEW: Image Edit Route =====

@image_bp.route("/api/image/edit", methods=["POST"])
def image_edit():
    """
    Edit an image with a prompt (e.g., add/remove elements)
    """
    try:
        if 'image' not in request.files:
            return jsonify({"success": False, "error": "No image file provided"}), 400
        
        image_file = request.files['image']
        if image_file.filename == '':
            return jsonify({"success": False, "error": "No image selected"}), 400
        
        data = request.form
        prompt = data.get("prompt", "").strip()
        mask_file = request.files.get('mask')  # Optional mask
        
        if not prompt:
            return jsonify({"success": False, "error": "No edit prompt provided"}), 400
        
        size = data.get("size", "1024x1024")
        if size not in ALLOWED_SIZES["dall-e-2"]:
            return jsonify({"success": False, "error": f"Invalid size. Allowed: {ALLOWED_SIZES['dall-e-2']}"}), 400
        
        client = get_client()
        
        # Prepare parameters
        edit_params = {
            "image": image_file,
            "prompt": prompt,
            "n": 1,
            "size": size,
            "response_format": "b64_json"
        }
        
        # Add mask if provided
        if mask_file and mask_file.filename != '':
            edit_params["mask"] = mask_file
        
        response = client.images.edit(**edit_params)
        
        # Save edited image
        img_b64 = response.data[0].b64_json
        download_path = save_image_b64(img_b64, "edits", "edit")
        
        return jsonify({
            "success": True,
            "path": download_path,
            "prompt": prompt,
            "size": size,
            "mask_used": mask_file is not None and mask_file.filename != ''
        })
        
    except Exception as e:
        return jsonify({
            "success": False, 
            "error": str(e)
        }), 500

# ===== NEW: Image Analysis Route =====

@image_bp.route("/api/image/analyze", methods=["POST"])
def image_analyze():
    """
    Analyze image content using llama-3.3-70b-versatile Vision
    """
    try:
        if 'image' not in request.files:
            return jsonify({"success": False, "error": "No image file provided"}), 400
        
        image_file = request.files['image']
        if image_file.filename == '':
            return jsonify({"success": False, "error": "No image selected"}), 400
        
        data = request.form
        prompt = data.get("prompt", "What's in this image? Describe it in detail.")
        
        client = get_client()
        
        # Analyze image with llama-3.3-70b-versatile Vision
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile-vision-preview",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64.b64encode(image_file.read()).decode('utf-8')}"
                            }
                        },
                    ],
                }
            ],
            max_tokens=500,
        )
        
        analysis = response.choices[0].message.content
        
        return jsonify({
            "success": True,
            "analysis": analysis,
            "prompt_used": prompt,
            "model_used": "llama-3.3-70b-versatile-vision-preview"
        })
        
    except Exception as e:
        return jsonify({
            "success": False, 
            "error": str(e)
        }), 500

# ===== NEW: Image Generation Settings Route =====

@image_bp.route("/api/image/settings", methods=["GET"])
def get_image_settings():
    """
    Get available image generation settings and limits
    """
    return jsonify({
        "success": True,
        "settings": {
            "models": [
                {
                    "name": "dall-e-3",
                    "description": "Highest quality image generation",
                    "sizes": ALLOWED_SIZES["dall-e-3"],
                    "qualities": ["standard", "hd"],
                    "styles": ["vivid", "natural"],
                    "max_prompt_length": 4000
                },
                {
                    "name": "dall-e-2",
                    "description": "Standard quality image generation",
                    "sizes": ALLOWED_SIZES["dall-e-2"],
                    "qualities": ["standard"],
                    "styles": ["vivid"],
                    "max_prompt_length": 1000
                }
            ],
            "defaults": DEFAULT_SETTINGS,
            "limits": {
                "max_variations": 4,
                "max_edit_image_size": 4000000,  # 4MB
                "supported_formats": ["png", "jpg", "jpeg", "webp"]
            }
        }
    })

# ===== Backward Compatibility =====

@image_bp.route("/api/image/generate/legacy", methods=["POST"])
def image_generate_legacy():
    """
    Original image generation endpoint maintained for backward compatibility
    """
    try:
        data = request.get_json()
        prompt = data.get("prompt", "")
        size = data.get("size", "512x512")

        if not prompt:
            return jsonify({"success": False, "error": "No prompt provided"}), 400

        # Use old API style for compatibility
        response = openai.Image.create(
            prompt=prompt,
            n=1,
            size=size,
            response_format="b64_json",
            api_key=os.getenv("GROQ_API_KEY"),
        )
        img_b64 = response["data"][0]["b64_json"]
        img_bytes = base64.b64decode(img_b64)
        filename = f"{uuid.uuid4().hex}.png"
        filepath = os.path.join(GENERATED_DIR, filename)
        with open(filepath, "wb") as f:
            f.write(img_bytes)

        return jsonify({"success": True, "path": f"/download/image/{filename}"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})