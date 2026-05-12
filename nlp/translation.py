import openai
from ..utils.logger import get_logger

logger = get_logger(__name__)

class TranslationAgent:
    def __init__(self, api_key):
        openai.api_key = api_key
    
    def translate_text(self, text, target_language):
        """
        Translate text to the target language
        Args:
            text: Text to translate
            target_language: Language code (e.g., 'es', 'fr')
        Returns:
            Translated text
        """
        try:
            prompt = f"Translate the following text to {target_language}. Only provide the translation, no additional text:\n\n{text}"
            
            response = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=1000
            )
            
            return response.choices[0].message.content.strip()
        
        except Exception as e:
            logger.error(f"Error translating text: {str(e)}")
            raise