import pyttsx3
from ..utils.logger import get_logger

logger = get_logger(__name__)

class TextToSpeech:
    def __init__(self):
        self.engine = pyttsx3.init()
        self.engine.setProperty('rate', 150)  # Speed of speech
    
    def speak(self, text, language='en'):
        """
        Convert text to speech and play it
        Args:
            text: Text to speak
            language: Language code (not fully implemented)
        """
        try:
            # Basic language support - would need more sophisticated implementation
            voices = self.engine.getProperty('voices')
            if language.startswith('es'):
                self.engine.setProperty('voice', voices[2].id)  # Spanish voice if available
            elif language.startswith('fr'):
                self.engine.setProperty('voice', voices[3].id)  # French voice if available
            
            self.engine.say(text)
            self.engine.runAndWait()
        
        except Exception as e:
            logger.error(f"Error in text-to-speech: {str(e)}")
            raise