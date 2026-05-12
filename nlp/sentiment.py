import openai
from ..utils.logger import get_logger

logger = get_logger(__name__)

class SentimentAgent:
    def __init__(self, api_key):
        openai.api_key = api_key
    
    def analyze_sentiment(self, text):
        """
        Analyze the sentiment of the given text
        Args:
            text: Text to analyze
        Returns:
            Sentiment analysis result (positive, negative, neutral)
        """
        try:
            prompt = (
                "Analyze the sentiment of the following text. "
                "Respond with only one of these words: 'positive', 'negative', or 'neutral'.\n\n"
                f"Text: {text}"
            )
            
            response = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=10
            )
            
            return response.choices[0].message.content.lower().strip()
        
        except Exception as e:
            logger.error(f"Error analyzing sentiment: {str(e)}")
            raise