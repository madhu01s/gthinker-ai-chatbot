# backend/routes_downloads.py
from flask import Blueprint, send_from_directory, jsonify, request, abort
import os
import uuid
from werkzeug.utils import secure_filename
from datetime import datetime

downloads_bp = Blueprint("downloads_bp", __name__)

# ===== Enhanced Directory Configuration =====
BASE_DIR = os.path.join(os.getcwd(), "generated_downloads")
GENERATED_DIR = os.path.join(BASE_DIR, "images")
AUDIO_DIR = os.path.join(BASE_DIR, "audio")
DOCUMENTS_DIR = os.path.join(BASE_DIR, "documents")
TEMP_DIR = os.path.join(BASE_DIR, "temp")

# Create all directories
for directory in [BASE_DIR, GENERATED_DIR, AUDIO_DIR, DOCUMENTS_DIR, TEMP_DIR]:
    os.makedirs(directory, exist_ok=True)

# ===== Configuration =====
ALLOWED_EXTENSIONS = {
    'images': {'png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp'},
    'audio': {'mp3', 'wav', 'ogg', 'm4a'},
    'documents': {'pdf', 'txt', 'doc', 'docx', 'csv', 'json'}
}

MAX_FILE_AGE_HOURS = 24  # Auto-clean files older than 24 hours

# ===== Helper Functions =====

def allowed_file(filename, file_type='images'):
    """Check if file extension is allowed for the given file type"""
    if '.' not in filename:
        return False
    ext = filename.rsplit('.', 1)[1].lower()
    return ext in ALLOWED_EXTENSIONS.get(file_type, set())

def get_file_category(filename):
    """Determine file category based on extension"""
    if '.' not in filename:
        return 'unknown'
    
    ext = filename.rsplit('.', 1)[1].lower()
    
    for category, extensions in ALLOWED_EXTENSIONS.items():
        if ext in extensions:
            return category
    
    return 'unknown'

def get_download_directory(filename):
    """Get the appropriate download directory based on file type"""
    category = get_file_category(filename)
    
    if category == 'images':
        return GENERATED_DIR
    elif category == 'audio':
        return AUDIO_DIR
    elif category == 'documents':
        return DOCUMENTS_DIR
    else:
        return TEMP_DIR  # Unknown files go to temp

def cleanup_old_files():
    """Clean up files older than MAX_FILE_AGE_HOURS"""
    try:
        current_time = datetime.now().timestamp()
        max_age_seconds = MAX_FILE_AGE_HOURS * 3600
        
        for directory in [GENERATED_DIR, AUDIO_DIR, DOCUMENTS_DIR, TEMP_DIR]:
            if os.path.exists(directory):
                for filename in os.listdir(directory):
                    filepath = os.path.join(directory, filename)
                    if os.path.isfile(filepath):
                        file_age = current_time - os.path.getctime(filepath)
                        if file_age > max_age_seconds:
                            try:
                                os.remove(filepath)
                                print(f"Cleaned up old file: {filename}")
                            except Exception as e:
                                print(f"Error cleaning up {filename}: {str(e)}")
    except Exception as e:
        print(f"Error during file cleanup: {str(e)}")

def scan_downloads_directory():
    """Scan and return information about available downloads"""
    downloads_info = {
        'images': [],
        'audio': [],
        'documents': [],
        'temp': []
    }
    
    try:
        for category, directory in [
            ('images', GENERATED_DIR),
            ('audio', AUDIO_DIR),
            ('documents', DOCUMENTS_DIR),
            ('temp', TEMP_DIR)
        ]:
            if os.path.exists(directory):
                for filename in os.listdir(directory):
                    filepath = os.path.join(directory, filename)
                    if os.path.isfile(filepath):
                        file_info = {
                            'filename': filename,
                            'size': os.path.getsize(filepath),
                            'created': datetime.fromtimestamp(os.path.getctime(filepath)).isoformat(),
                            'category': category
                        }
                        downloads_info[category].append(file_info)
    
    except Exception as e:
        print(f"Error scanning downloads directory: {str(e)}")
    
    return downloads_info

# ===== Enhanced Routes =====

@downloads_bp.route("/download/image/<filename>")
def download_image(filename):
    """Original route maintained for backward compatibility"""
    return send_from_directory(GENERATED_DIR, filename)

@downloads_bp.route("/download/file/<filename>")
def download_file(filename):
    """
    Enhanced download endpoint that supports multiple file types
    Automatically routes to correct directory based on file type
    """
    try:
        # Secure the filename
        safe_filename = secure_filename(filename)
        if not safe_filename or safe_filename != filename:
            abort(400, description="Invalid filename")
        
        # Get the appropriate directory
        download_dir = get_download_directory(safe_filename)
        
        # Check if file exists
        file_path = os.path.join(download_dir, safe_filename)
        if not os.path.exists(file_path):
            abort(404, description="File not found")
        
        # Determine MIME type for better browser handling
        mime_types = {
            'png': 'image/png',
            'jpg': 'image/jpeg',
            'jpeg': 'image/jpeg',
            'gif': 'image/gif',
            'bmp': 'image/bmp',
            'webp': 'image/webp',
            'mp3': 'audio/mpeg',
            'wav': 'audio/wav',
            'ogg': 'audio/ogg',
            'm4a': 'audio/mp4',
            'pdf': 'application/pdf',
            'txt': 'text/plain',
            'doc': 'application/msword',
            'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            'csv': 'text/csv',
            'json': 'application/json'
        }
        
        ext = safe_filename.rsplit('.', 1)[1].lower() if '.' in safe_filename else ''
        mimetype = mime_types.get(ext, 'application/octet-stream')
        
        return send_from_directory(
            download_dir, 
            safe_filename, 
            as_attachment=True,
            mimetype=mimetype
        )
        
    except Exception as e:
        abort(500, description=f"Download error: {str(e)}")

@downloads_bp.route("/download/category/<category>/<filename>")
def download_by_category(category, filename):
    """
    Download file from specific category directory
    Useful for explicit category-based downloads
    """
    try:
        safe_filename = secure_filename(filename)
        safe_category = secure_filename(category)
        
        if not safe_filename or safe_filename != filename:
            abort(400, description="Invalid filename")
        
        # Map category to directory
        category_dirs = {
            'images': GENERATED_DIR,
            'audio': AUDIO_DIR,
            'documents': DOCUMENTS_DIR,
            'temp': TEMP_DIR
        }
        
        if safe_category not in category_dirs:
            abort(400, description="Invalid category")
        
        download_dir = category_dirs[safe_category]
        file_path = os.path.join(download_dir, safe_filename)
        
        if not os.path.exists(file_path):
            abort(404, description="File not found")
        
        return send_from_directory(download_dir, safe_filename, as_attachment=True)
        
    except Exception as e:
        abort(500, description=f"Download error: {str(e)}")

# ===== NEW: File Management Routes =====

@downloads_bp.route("/api/downloads/list")
def list_downloads():
    """List all available downloadable files with metadata"""
    try:
        downloads_info = scan_downloads_directory()
        
        # Add summary statistics
        total_files = 0
        total_size = 0
        
        for category, files in downloads_info.items():
            total_files += len(files)
            total_size += sum(file_info['size'] for file_info in files)
        
        return jsonify({
            'success': True,
            'downloads': downloads_info,
            'summary': {
                'total_files': total_files,
                'total_size_bytes': total_size,
                'total_size_mb': round(total_size / (1024 * 1024), 2),
                'categories': list(downloads_info.keys())
            }
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f"Failed to list downloads: {str(e)}"
        }), 500

@downloads_bp.route("/api/downloads/cleanup", methods=['POST'])
def cleanup_downloads():
    """Clean up old files manually"""
    try:
        cleanup_old_files()
        return jsonify({
            'success': True,
            'message': 'Download cleanup completed'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f"Cleanup failed: {str(e)}"
        }), 500

@downloads_bp.route("/api/downloads/delete/<category>/<filename>", methods=['DELETE'])
def delete_download(category, filename):
    """Delete a specific downloaded file"""
    try:
        safe_filename = secure_filename(filename)
        safe_category = secure_filename(category)
        
        category_dirs = {
            'images': GENERATED_DIR,
            'audio': AUDIO_DIR,
            'documents': DOCUMENTS_DIR,
            'temp': TEMP_DIR
        }
        
        if safe_category not in category_dirs:
            return jsonify({
                'success': False,
                'error': 'Invalid category'
            }), 400
        
        download_dir = category_dirs[safe_category]
        file_path = os.path.join(download_dir, safe_filename)
        
        if not os.path.exists(file_path):
            return jsonify({
                'success': False,
                'error': 'File not found'
            }), 404
        
        os.remove(file_path)
        
        return jsonify({
            'success': True,
            'message': f'File {safe_filename} deleted successfully'
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f"Delete failed: {str(e)}"
        }), 500

@downloads_bp.route("/api/downloads/info/<category>/<filename>")
def get_file_info(category, filename):
    """Get detailed information about a specific file"""
    try:
        safe_filename = secure_filename(filename)
        safe_category = secure_filename(category)
        
        category_dirs = {
            'images': GENERATED_DIR,
            'audio': AUDIO_DIR,
            'documents': DOCUMENTS_DIR,
            'temp': TEMP_DIR
        }
        
        if safe_category not in category_dirs:
            return jsonify({
                'success': False,
                'error': 'Invalid category'
            }), 400
        
        download_dir = category_dirs[safe_category]
        file_path = os.path.join(download_dir, safe_filename)
        
        if not os.path.exists(file_path):
            return jsonify({
                'success': False,
                'error': 'File not found'
            }), 404
        
        file_stats = os.stat(file_path)
        
        return jsonify({
            'success': True,
            'file_info': {
                'filename': safe_filename,
                'category': safe_category,
                'size_bytes': file_stats.st_size,
                'size_mb': round(file_stats.st_size / (1024 * 1024), 2),
                'created': datetime.fromtimestamp(file_stats.st_ctime).isoformat(),
                'modified': datetime.fromtimestamp(file_stats.st_mtime).isoformat(),
                'path': file_path
            }
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f"Failed to get file info: {str(e)}"
        }), 500

# ===== NEW: Utility Routes =====

@downloads_bp.route("/api/downloads/stats")
def download_stats():
    """Get download statistics"""
    try:
        downloads_info = scan_downloads_directory()
        
        stats = {
            'total_files': 0,
            'total_size_bytes': 0,
            'files_by_category': {},
            'oldest_file': None,
            'newest_file': None
        }
        
        all_files = []
        
        for category, files in downloads_info.items():
            stats['files_by_category'][category] = len(files)
            stats['total_files'] += len(files)
            
            for file_info in files:
                stats['total_size_bytes'] += file_info['size']
                all_files.append(file_info)
        
        # Find oldest and newest files
        if all_files:
            all_files.sort(key=lambda x: x['created'])
            stats['oldest_file'] = all_files[0]
            stats['newest_file'] = all_files[-1]
        
        stats['total_size_mb'] = round(stats['total_size_bytes'] / (1024 * 1024), 2)
        
        return jsonify({
            'success': True,
            'stats': stats
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f"Failed to get stats: {str(e)}"
        }), 500

# Initialize cleanup on startup
cleanup_old_files()