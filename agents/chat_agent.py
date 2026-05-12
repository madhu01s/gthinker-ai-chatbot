import openai
from ..utils.logger import get_logger

logger = get_logger(__name__)

class ChatAgent:
    def __init__(self, api_key):
        openai.api_key = api_key
        self.model = "gpt-3.5-turbo"
    
    def set_model(self, model):
        """Set the AI model to use"""
        self.model = model
    
    def generate_response(self, message, conversation_history=None):
        """
        Generate a response to the user's message
        Args:
            message: The user's message
            conversation_history: List of previous messages in the conversation
        Returns:
            Generated response
        """
        try:
            messages = [{"role": "user", "content": message}]
            
            if conversation_history:
                messages = conversation_history + messages
            
            response = openai.ChatCompletion.create(
                model=self.model,
                messages=messages,
                temperature=0.7,
                max_tokens=1000
            )
            
            return response.choices[0].message.content
        
        except Exception as e:
            logger.error(f"Error generating chat response: {str(e)}")
            raise