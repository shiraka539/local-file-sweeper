import os
import time
from pathlib import Path
from datetime import datetime

TARGET_JUNK_DIRS = {'node_modules', '.venv', 'venv', '.gradle', 'build', 'dist', '__pycache__'}
MEDIA_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.mp4'}

def format_size(size_in_bytes):
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size_in_bytes < 1024.0:
            return f"{size_in_bytes:.1f} {unit}"
        size_in_bytes /= 1024.0
    return f"{size_in_bytes:.1f} PB"

def get_dir_size(path):
    total = 0
    try:
        for entry in os.scandir(path):
            if entry.is_file(follow_symlinks=False):
                total += entry.stat(follow_symlinks=False).st_size
            elif entry.is_dir(follow_symlinks=False):
                total += get_dir_size(entry.path)
    except (PermissionError, FileNotFoundError):
        pass
    return total

# 【復活】全体のファイル・フォルダ数をカウントする関数
def count_total_items(target_folder):
    total = 0
    try:
        for root, dirs, files in os.walk(target_folder):
            dirs[:] = [d for d in dirs if not d.startswith('.git')] # .gitは無視
            total += len(dirs) + len(files)
    except Exception:
        pass
    return max(total, 1) # 0割りを防ぐ

def scan_old_dev_junk(target_folder, days_threshold=365, progress_callback=None, total_items=1):
    cutoff_time = time.time() - (days_threshold * 86400)
    results = []
    processed = 0
    
    try:
        for root, dirs, files in os.walk(target_folder):
            dirs[:] = [d for d in dirs if not d.startswith('.git')]
            
            for d in dirs:
                processed += 1
                if d in TARGET_JUNK_DIRS:
                    dir_path = os.path.join(root, d)
                    try:
                        mtime = os.path.getmtime(dir_path)
                        if mtime < cutoff_time:
                            size = get_dir_size(dir_path)
                            if size > 10 * 1024 * 1024:
                                results.append({
                                    "type": "folder",
                                    "name": d,
                                    "path": dir_path,
                                    "size_raw": size,
                                    "size_str": format_size(size),
                                    "last_modified": datetime.fromtimestamp(mtime).strftime('%Y-%m-%d')
                                })
                    except (PermissionError, FileNotFoundError):
                        continue
            
            processed += len(files)
            if progress_callback and processed % 100 == 0:
                percent = min(processed / total_items, 1.0)
                progress_callback(percent, "開発の残骸をスキャン中...")
                
    except Exception as e:
        print(f"Error: {e}")
        
    return sorted(results, key=lambda x: x['size_raw'], reverse=True)

def scan_media_files(target_folder, progress_callback=None, total_items=1):
    results = []
    processed = 0
    try:
        for root, dirs, files in os.walk(target_folder):
            dirs[:] = [d for d in dirs if not d.startswith('.git')]
            processed += len(dirs)
            for f in files:
                processed += 1
                ext = Path(f).suffix.lower()
                if ext in MEDIA_EXTENSIONS:
                    file_path = os.path.join(root, f)
                    try:
                        stat = os.stat(file_path)
                        size = stat.st_size
                        if size > 1 * 1024 * 1024:
                            results.append({
                                "type": "media",
                                "name": f,
                                "path": file_path,
                                "ext": ext,
                                "size_raw": size,
                                "size_str": format_size(size),
                                "last_modified": datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d')
                            })
                    except (PermissionError, FileNotFoundError):
                        continue
            
            if progress_callback and processed % 100 == 0:
                percent = min(processed / total_items, 1.0)
                progress_callback(percent, "メディアをスキャン中...")
    except Exception as e:
        print(f"Error: {e}")
        
    return sorted(results, key=lambda x: x['size_raw'], reverse=True)