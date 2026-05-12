import logging
import sys
import os
from datetime import datetime
from logging.handlers import RotatingFileHandler, TimedRotatingFileHandler

# Global configuration
LOG_DIR = "logs"
MAX_LOG_SIZE = 10 * 1024 * 1024  # 10 MB
BACKUP_COUNT = 5
LOG_LEVEL = logging.DEBUG

def ensure_log_directory():
    """Ensure log directory exists"""
    if not os.path.exists(LOG_DIR):
        os.makedirs(LOG_DIR, exist_ok=True)

def get_console_handler(formatter):
    """Create and configure console handler"""
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)  # Console shows INFO and above
    console_handler.setFormatter(formatter)
    return console_handler

def get_file_handler(formatter, log_type="app"):
    """Create and configure file handler with rotation"""
    ensure_log_directory()
    
    log_filename = os.path.join(LOG_DIR, f"{log_type}.log")
    
    # Use rotating file handler to prevent huge log files
    file_handler = RotatingFileHandler(
        log_filename,
        maxBytes=MAX_LOG_SIZE,
        backupCount=BACKUP_COUNT,
        encoding='utf-8'
    )
    file_handler.setLevel(logging.DEBUG)  # File contains all levels
    file_handler.setFormatter(formatter)
    return file_handler

def get_error_file_handler(formatter):
    """Create separate handler for error logs"""
    ensure_log_directory()
    
    error_filename = os.path.join(LOG_DIR, "errors.log")
    
    error_handler = RotatingFileHandler(
        error_filename,
        maxBytes=MAX_LOG_SIZE,
        backupCount=BACKUP_COUNT,
        encoding='utf-8'
    )
    error_handler.setLevel(logging.ERROR)  # Only errors go here
    error_handler.setFormatter(formatter)
    return error_handler

def get_detailed_formatter():
    """Formatter for detailed file logging"""
    return logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(funcName)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

def get_simple_formatter():
    """Formatter for clean console output"""
    return logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%H:%M:%S'
    )

def get_colored_formatter():
    """Formatter with colors for console output (if supported)"""
    try:
        from colorlog import ColoredFormatter
        
        return ColoredFormatter(
            '%(log_color)s%(asctime)s - %(name)s - %(levelname)s%(reset)s - %(message)s',
            datefmt='%H:%M:%S',
            log_colors={
                'DEBUG': 'cyan',
                'INFO': 'green',
                'WARNING': 'yellow',
                'ERROR': 'red',
                'CRITICAL': 'red,bg_white',
            }
        )
    except ImportError:
        # Fall back to simple formatter if colorlog not available
        return get_simple_formatter()

class RequestFilter(logging.Filter):
    """Filter to add request context to log records"""
    
    def filter(self, record):
        # Add request ID if available
        if not hasattr(record, 'request_id'):
            record.request_id = 'N/A'
        return True

def setup_logger_handlers(logger, name, level=LOG_LEVEL, enable_file_logging=True, enable_console=True):
    """Set up handlers for a logger instance"""
    
    # Clear any existing handlers to avoid duplicates
    logger.handlers.clear()
    
    # Set log level
    logger.setLevel(level)
    
    # Add request context filter
    logger.addFilter(RequestFilter())
    
    # Create formatters
    detailed_formatter = get_detailed_formatter()
    
    # Use colored formatter for console if available, otherwise simple
    console_formatter = get_colored_formatter()
    
    # Add console handler if enabled
    if enable_console:
        console_handler = get_console_handler(console_formatter)
        logger.addHandler(console_handler)
    
    # Add file handlers if enabled
    if enable_file_logging:
        # Main application log
        file_handler = get_file_handler(detailed_formatter, "app")
        logger.addHandler(file_handler)
        
        # Separate error log
        error_handler = get_error_file_handler(detailed_formatter)
        logger.addHandler(error_handler)
    
    # Prevent propagation to root logger to avoid duplicate messages
    logger.propagate = False
    
    return logger

def get_logger(name, level=LOG_LEVEL, enable_file_logging=True, enable_console=True):
    """
    Enhanced logger with file rotation, colored console output, and better formatting
    
    Args:
        name (str): Logger name (usually __name__)
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        enable_file_logging (bool): Whether to log to files
        enable_console (bool): Whether to log to console
    
    Returns:
        logging.Logger: Configured logger instance
    """
    logger = logging.getLogger(name)
    
    # Only setup if logger doesn't have handlers yet (to avoid duplicate handlers)
    if not logger.handlers:
        logger = setup_logger_handlers(logger, name, level, enable_file_logging, enable_console)
    
    return logger

def get_module_logger(module_name, level=LOG_LEVEL):
    """
    Get a logger configured for specific module with appropriate settings
    """
    return get_logger(module_name, level)

# ===== NEW: Specialized Loggers =====

def get_chat_logger():
    """Get logger specifically for chat-related activities"""
    logger = get_logger("chat", logging.INFO)
    
    # Add specific chat log file
    ensure_log_directory()
    chat_handler = RotatingFileHandler(
        os.path.join(LOG_DIR, "chat.log"),
        maxBytes=MAX_LOG_SIZE,
        backupCount=BACKUP_COUNT,
        encoding='utf-8'
    )
    chat_handler.setLevel(logging.INFO)
    chat_handler.setFormatter(get_detailed_formatter())
    logger.addHandler(chat_handler)
    
    return logger

def get_vision_logger():
    """Get logger specifically for vision analysis"""
    logger = get_logger("vision", logging.DEBUG)
    
    # Add specific vision log file
    ensure_log_directory()
    vision_handler = RotatingFileHandler(
        os.path.join(LOG_DIR, "vision.log"),
        maxBytes=MAX_LOG_SIZE,
        backupCount=BACKUP_COUNT,
        encoding='utf-8'
    )
    vision_handler.setLevel(logging.DEBUG)
    vision_handler.setFormatter(get_detailed_formatter())
    logger.addHandler(vision_handler)
    
    return logger

def get_personality_logger():
    """Get logger specifically for personality system"""
    logger = get_logger("personality", logging.INFO)
    return logger

# ===== NEW: Utility Functions =====

def log_function_call(logger):
    """
    Decorator to log function calls with arguments and return values
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            logger.debug(f"Calling {func.__name__} with args: {args}, kwargs: {kwargs}")
            try:
                result = func(*args, **kwargs)
                logger.debug(f"Function {func.__name__} returned: {result}")
                return result
            except Exception as e:
                logger.error(f"Function {func.__name__} failed with error: {str(e)}")
                raise
        return wrapper
    return decorator

def log_execution_time(logger):
    """
    Decorator to log function execution time
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            start_time = datetime.now()
            logger.debug(f"Starting {func.__name__}")
            
            try:
                result = func(*args, **kwargs)
                execution_time = (datetime.now() - start_time).total_seconds()
                logger.info(f"Function {func.__name__} executed in {execution_time:.2f} seconds")
                return result
            except Exception as e:
                execution_time = (datetime.now() - start_time).total_seconds()
                logger.error(f"Function {func.__name__} failed after {execution_time:.2f} seconds: {str(e)}")
                raise
        return wrapper
    return decorator

def set_log_level(level_name):
    """
    Set global log level for all loggers
    """
    global LOG_LEVEL
    level_map = {
        'DEBUG': logging.DEBUG,
        'INFO': logging.INFO,
        'WARNING': logging.WARNING,
        'ERROR': logging.ERROR,
        'CRITICAL': logging.CRITICAL
    }
    
    if level_name.upper() in level_map:
        LOG_LEVEL = level_map[level_name.upper()]
        # Update existing loggers
        for name in logging.Logger.manager.loggerDict:
            logger = logging.getLogger(name)
            logger.setLevel(LOG_LEVEL)
    else:
        raise ValueError(f"Invalid log level: {level_name}")

def get_log_files():
    """
    Get list of log files and their sizes
    """
    ensure_log_directory()
    log_files = []
    
    if os.path.exists(LOG_DIR):
        for filename in os.listdir(LOG_DIR):
            if filename.endswith('.log'):
                filepath = os.path.join(LOG_DIR, filename)
                size = os.path.getsize(filepath)
                log_files.append({
                    'name': filename,
                    'path': filepath,
                    'size_bytes': size,
                    'size_mb': round(size / (1024 * 1024), 2)
                })
    
    return log_files

def cleanup_old_logs(max_total_size_mb=100):
    """
    Clean up old log files if total size exceeds limit
    """
    ensure_log_directory()
    
    if not os.path.exists(LOG_DIR):
        return
    
    log_files = get_log_files()
    total_size_mb = sum(f['size_mb'] for f in log_files)
    
    if total_size_mb > max_total_size_mb:
        # Sort by modification time (oldest first)
        log_files.sort(key=lambda x: os.path.getmtime(x['path']))
        
        for log_file in log_files:
            try:
                os.remove(log_file['path'])
                total_size_mb -= log_file['size_mb']
                if total_size_mb <= max_total_size_mb:
                    break
            except Exception as e:
                print(f"Failed to delete log file {log_file['path']}: {str(e)}")

# ===== Backward Compatibility =====

# Original function maintained for backward compatibility
def get_logger_original(name):
    """
    Original get_logger function maintained for backward compatibility
    """
    logger = logging.getLogger(name)
    
    # Only setup basic console handler if no handlers exist
    if not logger.handlers:
        logger.setLevel(logging.DEBUG)
        
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        
        # Console handler
        ch = logging.StreamHandler(sys.stdout)
        ch.setFormatter(formatter)
        logger.addHandler(ch)
    
    return logger

# Alias original function name for compatibility
get_logger_compat = get_logger_original