import speech_recognition as sr
from ..utils.logger import get_logger

logger = get_logger(__name__)

class SpeechRecognizer:
    def __init__(self):
        self.recognizer = sr.Recognizer()
    
    def recognize_speech(self, audio_data=None, language='en-US'):
        """
        Convert speech to text
        Args:
            audio_data: Audio data to recognize (if None, uses microphone)
            language: Language code for recognition
        Returns:
            Recognized text
        """
        try:
            if audio_data is None:
                with sr.Microphone() as source:
                    logger.info("Listening...")
                    audio = self.recognizer.listen(source)
            else:
                audio = audio_data
            
            text = self.recognizer.recognize_google(audio, language=language)
            return text
        
        except sr.UnknownValueError:
            logger.warning("Could not understand audio")
            return ""
        except sr.RequestError as e:
            logger.error(f"Could not request results; {e}")
            raise
        except Exception as e:
            logger.error(f"Error in speech recognition: {str(e)}")
            raise