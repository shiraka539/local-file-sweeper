import cv2
import base64
import os

# OpenCVの余計な警告ログ（moov atom not found等）をターミナルに出さない魔法
os.environ["OPENCV_LOG_LEVEL"] = "SILENT"

def get_video_thumbnail(video_path):
    """MP4のサムネイルを安全に生成する"""
    try:
        # ファイルサイズが小さすぎる（壊れている・空ファイル）場合は即スキップ
        if os.path.getsize(video_path) < 1024:
            return None
    except Exception:
        return None

    try:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return None
            
        success, frame = cap.read()
        cap.release()
        
        if success:
            frame = cv2.resize(frame, (150, 100))
            _, buffer = cv2.imencode('.jpg', frame)
            return base64.b64encode(buffer).decode('utf-8')
    except Exception:
        pass
        
    return None