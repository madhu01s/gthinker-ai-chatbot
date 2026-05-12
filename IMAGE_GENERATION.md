# Image Generation Feature - Hugging Face Stable Diffusion XL

## Overview
This Flask chatbot now includes image generation capabilities using **Hugging Face's Stable Diffusion XL** model through their Inference API.

## Setup Instructions

### 1. Get Hugging Face API Key
1. Visit [Hugging Face](https://huggingface.co/signup)
2. Create a free account or sign in
3. Go to [API Tokens](https://huggingface.co/settings/tokens)
4. Create a new access token (read or write permissions)
5. Copy the token

### 2. Configure .env File
Add your Hugging Face API key to your `.env` file:

```
GROQ_API_KEY=gsk_your_groq_key_here
HUGGINGFACE_API_KEY=hf_your_token_here
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

The following packages are used:
- `requests` - For HTTP calls to Hugging Face API
- `Pillow` - For image handling
- `groq` - For text-based LLM inference

## API Endpoints

### Generate Image

**Endpoint:** `POST /api/generate-image`

**Request:**
```json
{
    "prompt": "a futuristic city with flying cars at sunset"
}
```

**Success Response (200):**
```json
{
    "success": true,
    "image_url": "/static/generated/sdxl_a1b2c3d4e5f6g7h8.png",
    "model_used": "stabilityai/stable-diffusion-xl-base-1.0",
    "prompt": "a futuristic city with flying cars at sunset"
}
```

**Error Response (400/500):**
```json
{
    "success": false,
    "error": "Error description here"
}
```

### Alternative Endpoint
**Endpoint:** `POST /api/generate-image-gpt`

Same functionality as above. Both endpoints generate images using Stable Diffusion XL.

## Code Implementation Details

### New Components Added

#### 1. **Imports**
```python
import requests  # For HTTP API calls
```

#### 2. **Configuration**
```python
GENERATED_IMAGES_FOLDER = os.path.join("static", "generated")  # Image output folder
hf_api_key = os.getenv("HUGGINGFACE_API_KEY")  # API key loading
```

#### 3. **Image Generation Function**
```python
def generate_image_gpt5(prompt: str, previous_response_id: Optional[str] = None) -> Dict
```
- Validates input prompt (max 1000 characters)
- Calls Hugging Face Inference API
- Saves image to `static/generated/` directory
- Returns success/error response

#### 4. **Flask Route**
```python
@app.route("/api/generate-image", methods=["POST"])
def api_generate_image()
```
- Validates request JSON
- Checks API key configuration
- Calls image generation function
- Returns appropriate HTTP response

## Features

✅ **Text-to-Image Generation** - Convert any text prompt to image
✅ **Stable Diffusion XL** - State-of-the-art image generation model
✅ **Automatic File Management** - Generated images saved with unique UUIDs
✅ **Error Handling** - Graceful error handling with informative messages
✅ **Timeout Protection** - 120-second timeout for API calls
✅ **Prompt Validation** - Input validation to prevent issues
✅ **Configuration Optional** - Works without API key (returns error message)

## File Structure

```
backend/
├── static/
│   └── generated/          # Generated images stored here
│       └── sdxl_xxxxx.png  # Format: sdxl_<uuid>.png
├── .env                    # Configuration (add HUGGINGFACE_API_KEY)
├── .env.example           # Example configuration
├── app.py                 # Main Flask app (updated with image generation)
└── requirements.txt       # Dependencies (updated with groq)
```

## Image Naming Convention

Generated images are named with the format:
```
sdxl_<uuid>.png
```
Example: `sdxl_a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6.png`

This ensures unique filenames and prevents collisions.

## Access Generated Images

Generated images are accessible via:
```
http://localhost:5000/static/generated/sdxl_xxxxx.png
```

The `image_url` in API responses is already in this format.

## Error Handling

The implementation handles:
- ❌ Missing HUGGINGFACE_API_KEY
- ❌ Invalid/empty prompts
- ❌ Prompts exceeding 1000 characters
- ❌ API timeouts (120+ seconds)
- ❌ Network connection errors
- ❌ API rate limiting
- ❌ Model loading delays

## Performance Notes

- **First Generation**: May take 30-60 seconds (model loading)
- **Subsequent Generations**: 10-20 seconds typically
- **Wait for Model**: API automatically waits if model is loading
- **Timeout**: 120 seconds before timeout

## Pricing

Hugging Face free tier provides:
- Limited inference calls per month
- Access to Stable Diffusion XL

For production use, consider:
- Upgrading to Hugging Face Pro
- Using alternative image generation services
- Running models locally

## Testing the Feature

### Using curl:
```bash
curl -X POST http://localhost:5000/api/generate-image \
  -H "Content-Type: application/json" \
  -d '{"prompt": "a beautiful sunset over mountains"}'
```

### Using Python requests:
```python
import requests

response = requests.post(
    "http://localhost:5000/api/generate-image",
    json={"prompt": "a futuristic city with flying cars"}
)

data = response.json()
if data["success"]:
    print(f"Image generated: {data['image_url']}")
else:
    print(f"Error: {data['error']}")
```

## Troubleshooting

### "HUGGINGFACE_API_KEY not configured"
- Add your API key to `.env` file
- Restart Flask application
- Verify token has correct permissions

### "Image generation timed out"
- Hugging Face API might be slow or overloaded
- Wait a moment and try again
- Try with a shorter/simpler prompt

### "Connection error"
- Check internet connection
- Verify Hugging Face API is accessible
- Check firewall settings

### Images not saving
- Verify `static/generated/` folder exists (auto-created)
- Check write permissions to `static/` directory
- Check available disk space

## Integrated Features

This image generation works alongside:
- ✅ Groq LLM (text generation, analysis)
- ✅ Vision analysis (image understanding)
- ✅ Text-to-speech
- ✅ File processing
- ✅ Sentiment analysis

## Future Enhancements

Possible improvements:
- Add image style parameters (art style, quality, etc.)
- Support for negative prompts
- Image size/resolution options
- Image upscaling
- Multiple image generation per prompt
- Image caching to avoid duplicate generation
- Database logging of generation history
