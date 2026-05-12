from ..pdf.pdf_utils import extract_text_from_pdf
from ..utils.logger import get_logger
import docx
import os

logger = get_logger(__name__)

class FileProcessor:
    @staticmethod
    def process_file(file_path):
        """
        Process uploaded file and extract text
        Args:
            file_path: Path to the uploaded file
        Returns:
            Extracted text content
        """
        try:
            extension = os.path.splitext(file_path)[1].lower()
            
            if extension == '.pdf':
                return extract_text_from_pdf(file_path)
            elif extension == '.docx':
                doc = docx.Document(file_path)
                return '\n'.join([para.text for para in doc.paragraphs])
            elif extension == '.txt':
                with open(file_path, 'r', encoding='utf-8') as f:
                    return f.read()
            else:
                raise ValueError(f"Unsupported file type: {extension}")
        
        except Exception as e:
            logger.error(f"Error processing file {file_path}: {str(e)}")
            raise