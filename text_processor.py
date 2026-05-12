import re
import nltk
from typing import List, Dict, Optional, Tuple
from collections import Counter
import string
from ..utils.logger import get_logger

logger = get_logger(__name__)

class TextProcessor:
    def __init__(self):
        self._ensure_nltk_resources()
    
    def _ensure_nltk_resources(self):
        """Download required NLTK resources"""
        try:
            nltk.data.find('tokenizers/punkt')
        except LookupError:
            try:
                nltk.download('punkt', quiet=True)
                nltk.download('stopwords', quiet=True)
                nltk.download('vader_lexicon', quiet=True)
                nltk.download('averaged_perceptron_tagger', quiet=True)
            except Exception as e:
                logger.warning(f"NLTK resources not available: {str(e)}")
    
    @staticmethod
    def clean_text(text):
        """Clean and normalize text"""
        try:
            # Remove extra whitespace
            text = ' '.join(text.split())
            # Remove special characters except basic punctuation
            text = re.sub(r'[^\w\s.,!?;:()-]', '', text)
            return text.strip()
        except Exception as e:
            logger.error(f"Error cleaning text: {str(e)}")
            return text
    
    @staticmethod
    def summarize_text(text, max_length=200):
        """
        Create a summary of the text (basic implementation)
        Args:
            text: Text to summarize
            max_length: Maximum length of summary
        Returns:
            Summary text
        """
        try:
            if len(text) <= max_length:
                return text
            
            # Split into sentences (basic implementation)
            sentences = re.split(r'[.!?]', text)
            sentences = [s.strip() for s in sentences if s.strip()]
            
            # Take first few sentences that fit in max_length
            summary = []
            current_length = 0
            for sentence in sentences:
                if current_length + len(sentence) <= max_length:
                    summary.append(sentence)
                    current_length += len(sentence)
                else:
                    break
            
            return '. '.join(summary) + '.'
        
        except Exception as e:
            logger.error(f"Error summarizing text: {str(e)}")
            return text[:max_length]

    # ===== NEW: Advanced Text Analysis Methods =====

    @staticmethod
    def extract_sentences(text: str) -> List[str]:
        """
        Extract sentences from text using NLTK
        """
        try:
            sentences = nltk.sent_tokenize(text)
            return [s.strip() for s in sentences if s.strip()]
        except Exception as e:
            logger.warning(f"Falling back to regex sentence splitting: {str(e)}")
            # Fallback to regex-based splitting
            sentences = re.split(r'[.!?]+', text)
            return [s.strip() for s in sentences if s.strip()]

    @staticmethod
    def extract_paragraphs(text: str) -> List[str]:
        """
        Extract paragraphs from text
        """
        try:
            paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
            return paragraphs
        except Exception as e:
            logger.error(f"Error extracting paragraphs: {str(e)}")
            return [text]

    @staticmethod
    def count_words(text: str) -> Dict[str, int]:
        """
        Count words, characters, and sentences in text
        """
        try:
            words = text.split()
            sentences = TextProcessor.extract_sentences(text)
            paragraphs = TextProcessor.extract_paragraphs(text)
            
            return {
                'words': len(words),
                'characters': len(text),
                'characters_no_spaces': len(text.replace(' ', '')),
                'sentences': len(sentences),
                'paragraphs': len(paragraphs),
                'average_word_length': round(len(text.replace(' ', '')) / max(len(words), 1), 2),
                'average_sentence_length': round(len(words) / max(len(sentences), 1), 2)
            }
        except Exception as e:
            logger.error(f"Error counting text metrics: {str(e)}")
            return {'words': 0, 'characters': 0, 'sentences': 0, 'paragraphs': 0}

    @staticmethod
    def extract_keywords(text: str, top_k: int = 10, exclude_stopwords: bool = True) -> List[Tuple[str, int]]:
        """
        Extract most frequent keywords from text
        """
        try:
            # Clean and tokenize text
            text_clean = TextProcessor.clean_text(text)
            words = text_clean.lower().split()
            
            # Remove stopwords if requested
            if exclude_stopwords:
                try:
                    from nltk.corpus import stopwords
                    stop_words = set(stopwords.words('english'))
                    words = [word for word in words if word not in stop_words and len(word) > 2]
                except Exception:
                    # Fallback if NLTK stopwords not available
                    common_stopwords = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by'}
                    words = [word for word in words if word not in common_stopwords and len(word) > 2]
            
            # Remove punctuation from words
            words = [word.strip(string.punctuation) for word in words if word.strip(string.punctuation)]
            
            # Count word frequencies
            word_freq = Counter(words)
            
            # Return top k keywords
            return word_freq.most_common(top_k)
            
        except Exception as e:
            logger.error(f"Error extracting keywords: {str(e)}")
            return []

    @staticmethod
    def analyze_sentiment(text: str) -> Dict[str, float]:
        """
        Analyze sentiment using NLTK's VADER
        """
        try:
            from nltk.sentiment import SentimentIntensityAnalyzer
            sia = SentimentIntensityAnalyzer()
            sentiment_scores = sia.polarity_scores(text)
            
            # Categorize sentiment
            compound = sentiment_scores['compound']
            if compound >= 0.05:
                sentiment_label = 'positive'
            elif compound <= -0.05:
                sentiment_label = 'negative'
            else:
                sentiment_label = 'neutral'
            
            return {
                'compound': compound,
                'positive': sentiment_scores['pos'],
                'negative': sentiment_scores['neg'],
                'neutral': sentiment_scores['neu'],
                'label': sentiment_label
            }
            
        except Exception as e:
            logger.warning(f"Sentiment analysis not available: {str(e)}")
            # Fallback sentiment analysis
            positive_words = {'good', 'great', 'excellent', 'amazing', 'wonderful', 'fantastic', 'awesome', 'love', 'like'}
            negative_words = {'bad', 'terrible', 'awful', 'horrible', 'hate', 'dislike', 'worst', 'poor'}
            
            words = set(text.lower().split())
            positive_count = len(words.intersection(positive_words))
            negative_count = len(words.intersection(negative_words))
            total_sentiment_words = positive_count + negative_count
            
            if total_sentiment_words == 0:
                return {'compound': 0, 'positive': 0, 'negative': 0, 'neutral': 1, 'label': 'neutral'}
            
            compound_score = (positive_count - negative_count) / total_sentiment_words
            return {
                'compound': compound_score,
                'positive': positive_count / total_sentiment_words,
                'negative': negative_count / total_sentiment_words,
                'neutral': 0,
                'label': 'positive' if compound_score > 0 else 'negative' if compound_score < 0 else 'neutral'
            }

    @staticmethod
    def extract_entities_basic(text: str) -> List[Dict[str, str]]:
        """
        Basic named entity recognition using pattern matching
        """
        try:
            entities = []
            
            # Simple patterns for common entity types
            patterns = {
                'PERSON': r'\b[A-Z][a-z]+ [A-Z][a-z]+\b',  # Simple person names
                'ORGANIZATION': r'\b[A-Z][a-zA-Z]+ (Inc|Corp|Company|LLC|Ltd)\b',
                'EMAIL': r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
                'URL': r'https?://[^\s]+',
                'PHONE': r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b'
            }
            
            for entity_type, pattern in patterns.items():
                matches = re.finditer(pattern, text)
                for match in matches:
                    entities.append({
                        'text': match.group(),
                        'type': entity_type,
                        'start': match.start(),
                        'end': match.end()
                    })
            
            return entities
            
        except Exception as e:
            logger.error(f"Error extracting entities: {str(e)}")
            return []

    @staticmethod
    def calculate_readability(text: str) -> Dict[str, float]:
        """
        Calculate basic readability scores
        """
        try:
            from textstat import flesch_reading_ease, flesch_kincaid_grade, smog_index
            
            scores = {
                'flesch_reading_ease': flesch_reading_ease(text),
                'flesch_kincaid_grade': flesch_kincaid_grade(text),
                'smog_index': smog_index(text)
            }
            
            # Interpret Flesch Reading Ease
            flesch_score = scores['flesch_reading_ease']
            if flesch_score >= 90:
                readability_level = "Very Easy"
            elif flesch_score >= 80:
                readability_level = "Easy"
            elif flesch_score >= 70:
                readability_level = "Fairly Easy"
            elif flesch_score >= 60:
                readability_level = "Standard"
            elif flesch_score >= 50:
                readability_level = "Fairly Difficult"
            elif flesch_score >= 30:
                readability_level = "Difficult"
            else:
                readability_level = "Very Confusing"
            
            scores['readability_level'] = readability_level
            return scores
            
        except ImportError:
            logger.warning("Textstat not available for readability scores")
            # Fallback readability calculation
            words = text.split()
            sentences = TextProcessor.extract_sentences(text)
            
            if len(words) == 0 or len(sentences) == 0:
                return {'readability_level': 'Unknown', 'error': 'Insufficient text'}
            
            avg_sentence_length = len(words) / len(sentences)
            avg_word_length = sum(len(word) for word in words) / len(words)
            
            # Simple heuristic
            if avg_sentence_length < 15 and avg_word_length < 5:
                level = "Easy"
            elif avg_sentence_length < 20 and avg_word_length < 6:
                level = "Standard"
            elif avg_sentence_length < 25 and avg_word_length < 7:
                level = "Moderate"
            else:
                level = "Difficult"
            
            return {'readability_level': level, 'avg_sentence_length': avg_sentence_length, 'avg_word_length': avg_word_length}

    @staticmethod
    def detect_language(text: str) -> str:
        """
        Basic language detection using common words
        """
        try:
            # Common words for different languages
            language_indicators = {
                'english': {'the', 'and', 'is', 'in', 'to', 'of', 'a', 'that', 'it', 'for'},
                'spanish': {'el', 'la', 'de', 'que', 'y', 'en', 'un', 'es', 'se', 'no'},
                'french': {'le', 'de', 'et', 'la', 'les', 'des', 'en', 'un', 'du', 'que'},
                'german': {'der', 'die', 'das', 'und', 'in', 'den', 'von', 'zu', 'dem', 'mit'}
            }
            
            words = set(text.lower().split())
            scores = {}
            
            for lang, indicators in language_indicators.items():
                common_words = words.intersection(indicators)
                scores[lang] = len(common_words)
            
            if not scores:
                return 'unknown'
            
            detected_language = max(scores.items(), key=lambda x: x[1])
            return detected_language[0] if detected_language[1] > 0 else 'unknown'
            
        except Exception as e:
            logger.error(f"Error detecting language: {str(e)}")
            return 'unknown'

    @staticmethod
    def extract_phrases(text: str, min_occurrence: int = 2) -> List[Tuple[str, int]]:
        """
        Extract common phrases (n-grams) from text
        """
        try:
            words = text.lower().split()
            
            # Generate 2-word and 3-word phrases
            phrases = {}
            
            # 2-word phrases
            for i in range(len(words) - 1):
                phrase = f"{words[i]} {words[i+1]}"
                phrases[phrase] = phrases.get(phrase, 0) + 1
            
            # 3-word phrases
            for i in range(len(words) - 2):
                phrase = f"{words[i]} {words[i+1]} {words[i+2]}"
                phrases[phrase] = phrases.get(phrase, 0) + 1
            
            # Filter by minimum occurrence
            common_phrases = [(phrase, count) for phrase, count in phrases.items() 
                             if count >= min_occurrence and len(phrase) > 5]
            
            # Sort by frequency
            common_phrases.sort(key=lambda x: x[1], reverse=True)
            
            return common_phrases[:20]  # Return top 20
            
        except Exception as e:
            logger.error(f"Error extracting phrases: {str(e)}")
            return []

    # ===== NEW: Text Transformation Methods =====

    @staticmethod
    def convert_case(text: str, case_type: str = 'lower') -> str:
        """
        Convert text to different cases
        """
        case_type = case_type.lower()
        if case_type == 'upper':
            return text.upper()
        elif case_type == 'title':
            return text.title()
        elif case_type == 'sentence':
            return text.capitalize()
        else:  # lower
            return text.lower()

    @staticmethod
    def remove_sensitive_info(text: str) -> str:
        """
        Remove potentially sensitive information
        """
        try:
            # Remove email addresses
            text = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '[EMAIL]', text)
            
            # Remove phone numbers
            text = re.sub(r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b', '[PHONE]', text)
            
            # Remove URLs
            text = re.sub(r'https?://[^\s]+', '[URL]', text)
            
            # Remove credit card numbers (basic pattern)
            text = re.sub(r'\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b', '[CREDIT_CARD]', text)
            
            return text
            
        except Exception as e:
            logger.error(f"Error removing sensitive info: {str(e)}")
            return text

    # ===== NEW: Comprehensive Text Analysis =====

    @staticmethod
    def comprehensive_analysis(text: str) -> Dict:
        """
        Perform comprehensive text analysis
        """
        try:
            analysis = {}
            
            # Basic metrics
            analysis['metrics'] = TextProcessor.count_words(text)
            
            # Sentiment analysis
            analysis['sentiment'] = TextProcessor.analyze_sentiment(text)
            
            # Keywords
            analysis['keywords'] = TextProcessor.extract_keywords(text, top_k=15)
            
            # Entities
            analysis['entities'] = TextProcessor.extract_entities_basic(text)
            
            # Readability
            analysis['readability'] = TextProcessor.calculate_readability(text)
            
            # Language detection
            analysis['language'] = TextProcessor.detect_language(text)
            
            # Common phrases
            analysis['phrases'] = TextProcessor.extract_phrases(text)
            
            return analysis
            
        except Exception as e:
            logger.error(f"Error in comprehensive analysis: {str(e)}")
            return {'error': str(e)}

    # ===== Backward Compatibility =====

    @staticmethod
    def process_text(text: str, operation: str = 'clean') -> str:
        """
        Unified text processing method for backward compatibility
        """
        if operation == 'clean':
            return TextProcessor.clean_text(text)
        elif operation == 'summarize':
            return TextProcessor.summarize_text(text)
        elif operation == 'lower':
            return TextProcessor.convert_case(text, 'lower')
        elif operation == 'upper':
            return TextProcessor.convert_case(text, 'upper')
        else:
            return text