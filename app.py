"""
Object Detection System - Main Flask Application
A comprehensive system for real-time object detection with camera management,
model uploading, ROI configuration, and reporting.
"""

import os
import sys
import logging
from pathlib import Path
from datetime import datetime
from flask import Flask, render_template, Response, request, jsonify, send_file, send_from_directory
from flask_cors import CORS
from werkzeug.utils import secure_filename
import cv2
import io
import csv
import base64
import numpy as np

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

# Import core modules
from db.sqlite_manager import SQLiteManager
from core.config_manager import ConfigManager
from core.label_manager import LabelManager
from core.model_manager import ModelManager
from core.camera_manager import CameraManager
from core.roi_manager import ROIManager
from core.detection_engine import DetectionEngine
from core.scheduler import DetectionScheduler

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/app.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure required directories exist
Path('logs').mkdir(exist_ok=True)
Path('uploads/models').mkdir(parents=True, exist_ok=True)
Path('uploads/images').mkdir(parents=True, exist_ok=True)
Path('data').mkdir(exist_ok=True)

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100MB max file size
CORS(app)

# Initialize system components
logger.info("Initializing system components...")
db = SQLiteManager('data/detections.db')
config = ConfigManager(db)
labels = LabelManager(db)
model = ModelManager(db, labels)
camera = CameraManager(db)
roi = ROIManager(db)
engine = DetectionEngine(camera, model, roi, config, db)
scheduler = DetectionScheduler(engine, config, db)

logger.info("System initialization complete")

# Start scheduler
scheduler.start()
engine.enable_detection(True)


# ==================== WEB ROUTES ====================

@app.route('/')
def index():
    """Main dashboard"""
    return render_template('dashboard.html')


@app.route('/settings')
def settings():
    """Settings page"""
    return render_template('settings.html')


@app.route('/reports')
def reports():
    """Reports page"""
    return render_template('reports.html')


@app.route('/cameras')
def cameras_page():
    """Camera management page"""
    return render_template('cameras.html')


@app.route('/models')
def models_page():
    """Model management page"""
    return render_template('models.html')


@app.route('/labels')
def labels_page():
    """Label management page"""
    return render_template('labels.html')


# ==================== VIDEO STREAMING ====================

def generate_video_stream():
    """Generate MJPEG video stream with detections"""
    while True:
        try:
            frame = engine.get_frame_with_detections(
                draw_roi=True,
                draw_boxes=True
            )
            
            if frame is None:
                # Generate black frame if no camera
                frame = np.zeros((480, 640, 3), dtype=np.uint8)
                cv2.putText(frame, 'No Camera Feed', (180, 240),
                           cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
            
            # Encode frame
            _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
            frame_bytes = buffer.tobytes()
            
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
            
        except Exception as e:
            logger.error(f"Video stream error: {e}")
            import time
            time.sleep(0.1)


@app.route('/video_feed')
def video_feed():
    """Video streaming route"""
    return Response(generate_video_stream(),
                   mimetype='multipart/x-mixed-replace; boundary=frame')


# ==================== SYSTEM API ====================

@app.route('/api/system/status')
def api_system_status():
    """Get system status"""
    return jsonify({
        'camera': camera.get_camera_info(),
        'model': model.get_model_info(),
        'stats': engine.get_stats(),
        'timestamp': datetime.now().isoformat()
    })


@app.route('/api/system/config', methods=['GET', 'POST'])
def api_system_config():
    """Get or update system configuration"""
    if request.method == 'POST':
        data = request.json
        for key, value in data.items():
            config.set(key, value)
        config.reload()
        return jsonify({'status': 'success', 'config': config.get_all()})
    else:
        return jsonify(config.get_all())


# ==================== CAMERA API ====================

@app.route('/api/cameras', methods=['GET', 'POST'])
def api_cameras():
    """Get all cameras or add new camera"""
    if request.method == 'POST':
        data = request.json
        try:
            camera_id = db.add_camera(
                camera_name=data['camera_name'],
                camera_type=data['camera_type'],
                camera_index=data.get('camera_index'),
                camera_url=data.get('camera_url'),
                resolution_width=data.get('resolution_width', 1280),
                resolution_height=data.get('resolution_height', 720),
                fps=data.get('fps', 20)
            )
            return jsonify({'status': 'success', 'camera_id': camera_id})
        except Exception as e:
            return jsonify({'status': 'error', 'message': str(e)}), 400
    else:
        cameras = db.get_cameras()
        return jsonify(cameras)


@app.route('/api/cameras/<int:camera_id>', methods=['PUT', 'DELETE'])
def api_camera_detail(camera_id):
    """Update or delete camera"""
    if request.method == 'PUT':
        data = request.json
        try:
            db.update_camera(camera_id, **data)
            return jsonify({'status': 'success'})
        except Exception as e:
            return jsonify({'status': 'error', 'message': str(e)}), 400
    
    elif request.method == 'DELETE':
        try:
            db.update_camera(camera_id, is_active=0)
            return jsonify({'status': 'success'})
        except Exception as e:
            return jsonify({'status': 'error', 'message': str(e)}), 400


@app.route('/api/cameras/<int:camera_id>/activate', methods=['POST'])
def api_activate_camera(camera_id):
    """Activate a camera"""
    try:
        if camera.switch_camera(camera_id):
            # Reload ROI zones for new camera
            roi.load_roi_zones(camera_id)
            return jsonify({'status': 'success'})
        else:
            return jsonify({'status': 'error', 'message': 'Failed to activate camera'}), 400
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 400


@app.route('/api/cameras/test', methods=['POST'])
def api_test_camera():
    """Test camera connection"""
    data = request.json
    success, message = camera.test_camera(data)
    return jsonify({'success': success, 'message': message})


# ==================== MODEL API ====================

@app.route('/api/models', methods=['GET'])
def api_models():
    """Get all models"""
    models = db.get_models()
    return jsonify(models)


@app.route('/api/models/upload', methods=['POST'])
def api_upload_model():
    """Upload new TFLite model"""
    if 'model_file' not in request.files:
        return jsonify({'status': 'error', 'message': 'No file uploaded'}), 400
    
    file = request.files['model_file']
    if file.filename == '':
        return jsonify({'status': 'error', 'message': 'No file selected'}), 400
    
    if not file.filename.endswith('.tflite'):
        return jsonify({'status': 'error', 'message': 'Only .tflite files allowed'}), 400
    
    try:
        filename = secure_filename(file.filename)
        model_name = request.form.get('model_name', filename)
        description = request.form.get('description', '')
        
        # Save file
        filepath = os.path.join('uploads/models', filename)
        file.save(filepath)
        
        # Register model
        model_id = model.upload_model(filepath, model_name, description)
        
        db.log_action('model_upload', 'models', model_id, f'Uploaded model: {model_name}')
        
        return jsonify({'status': 'success', 'model_id': model_id})
        
    except Exception as e:
        logger.error(f"Model upload failed: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 400


@app.route('/api/models/<int:model_id>/activate', methods=['POST'])
def api_activate_model(model_id):
    """Activate a model"""
    try:
        if model.set_active_model(model_id):
            db.log_action('model_activate', 'models', model_id)
            return jsonify({'status': 'success'})
        else:
            return jsonify({'status': 'error', 'message': 'Failed to activate model'}), 400
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 400


@app.route('/api/models/info')
def api_model_info():
    """Get current model info"""
    return jsonify(model.get_model_info())


# ==================== LABEL API ====================

@app.route('/api/labels', methods=['GET', 'POST'])
def api_labels():
    """Get all labels or add new label"""
    if request.method == 'POST':
        data = request.json
        try:
            label_id = labels.add_label(
                label_name=data['label_name'],
                label_code=data.get('label_code'),
                color=data.get('color', '#FF0000')
            )
            return jsonify({'status': 'success', 'label_id': label_id})
        except Exception as e:
            return jsonify({'status': 'error', 'message': str(e)}), 400
    else:
        return jsonify(labels.get_all())


@app.route('/api/labels/<int:label_id>', methods=['PUT', 'DELETE'])
def api_label_detail(label_id):
    """Update or delete label"""
    if request.method == 'PUT':
        data = request.json
        try:
            labels.update_label(label_id, **data)
            return jsonify({'status': 'success'})
        except Exception as e:
            return jsonify({'status': 'error', 'message': str(e)}), 400
    
    elif request.method == 'DELETE':
        try:
            labels.delete_label(label_id)
            return jsonify({'status': 'success'})
        except Exception as e:
            return jsonify({'status': 'error', 'message': str(e)}), 400


# ==================== ROI API ====================

@app.route('/api/roi/zones', methods=['GET', 'POST'])
def api_roi_zones():
    """Get ROI zones or add new zone"""
    if request.method == 'POST':
        data = request.json
        try:
            zone_id = roi.add_zone(
                camera_id=data['camera_id'],
                zone_name=data['zone_name'],
                zone_type=data['zone_type'],
                coordinates=data['coordinates']
            )
            return jsonify({'status': 'success', 'zone_id': zone_id})
        except Exception as e:
            return jsonify({'status': 'error', 'message': str(e)}), 400
    else:
        camera_id = request.args.get('camera_id', type=int)
        zones = roi.get_roi_zones(camera_id=camera_id)
        return jsonify(zones)


@app.route('/api/roi/zones/<int:zone_id>', methods=['DELETE'])
def api_delete_roi_zone(zone_id):
    """Delete ROI zone"""
    try:
        roi.delete_zone(zone_id)
        return jsonify({'status': 'success'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 400


# ==================== DETECTION API ====================

@app.route('/api/detect/toggle', methods=['POST'])
def api_toggle_detection():
    """Toggle automatic detection"""
    engine.detection_enabled = not engine.detection_enabled
    return jsonify({'detection_enabled': engine.detection_enabled})


@app.route('/api/detect/manual', methods=['POST'])
def api_manual_detect():
    """Manual detection capture"""
    result = engine.manual_capture()
    return jsonify(result)


@app.route('/api/detect/upload', methods=['POST'])
def api_upload_detect():
    """Upload image for detection"""
    if 'image' not in request.files:
        return jsonify({'error': 'No image uploaded'}), 400
    
    file = request.files['image']
    image_data = file.read()
    
    result = engine.process_uploaded_image(image_data)
    return jsonify(result)


# ==================== DETECTION RECORDS API ====================

@app.route('/api/detections')
def api_detections():
    """Get detection records with filters"""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    camera_id = request.args.get('camera_id', type=int)
    label_filter = request.args.get('label')
    verdict = request.args.get('verdict')
    limit = request.args.get('limit', type=int, default=100)
    
    detections = db.get_detections(
        start_date=start_date,
        end_date=end_date,
        camera_id=camera_id,
        label_filter=label_filter,
        verdict=verdict,
        limit=limit
    )
    
    return jsonify(detections)


@app.route('/api/detections/<int:detection_id>/verdict', methods=['PUT'])
def api_update_verdict(detection_id):
    """Update detection verdict"""
    data = request.json
    verdict = data.get('verdict')
    notes = data.get('notes')
    
    try:
        db.update_detection_verdict(detection_id, verdict, notes)
        return jsonify({'status': 'success'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 400


@app.route('/api/detections/stats')
def api_detection_stats():
    """Get detection statistics"""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    stats = db.get_detection_stats(start_date, end_date)
    return jsonify(stats)


# ==================== REPORT/EXPORT API ====================

@app.route('/api/report')
def api_report():
    """Get report data"""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    label_filter = request.args.get('label')
    
    detections = db.get_detections(
        start_date=start_date,
        end_date=end_date,
        label_filter=label_filter,
        limit=1000
    )
    
    return jsonify(detections)


@app.route('/api/export_csv')
def api_export_csv():
    """Export detections as CSV"""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    label_filter = request.args.get('label')
    
    detections = db.get_detections(
        start_date=start_date,
        end_date=end_date,
        label_filter=label_filter,
        limit=10000
    )
    
    # Create CSV
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['ID', 'Camera', 'Label', 'Confidence', 'Detection Time', 
                     'Mode', 'Verdict', 'Image Path'])
    
    for det in detections:
        writer.writerow([
            det['id'],
            det.get('camera_name', 'N/A'),
            det['class_name'],
            f"{det['confidence']:.3f}",
            det['detection_time'],
            det['mode'],
            det.get('verdict', ''),
            det.get('image_path', '')
        ])
    
    # Return as file
    mem = io.BytesIO()
    mem.write(output.getvalue().encode('utf-8'))
    mem.seek(0)
    
    filename = f"detections_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    return send_file(mem, mimetype='text/csv', as_attachment=True, 
                     download_name=filename)


@app.route('/api/image/<path:filename>')
def api_get_image(filename):
    """Get detection image as base64"""
    try:
        with open(filename, 'rb') as f:
            image_data = f.read()
        
        encoded = base64.b64encode(image_data).decode('utf-8')
        return jsonify({'image': f'data:image/jpeg;base64,{encoded}'})
    except Exception as e:
        return jsonify({'error': 'Image not found'}), 404


# ==================== STATIC FILES ====================

@app.route('/static/<path:filename>')
def serve_static(filename):
    """Serve static files"""
    return send_from_directory('static', filename)


# ==================== ERROR HANDLERS ====================

@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Not found'}), 404


@app.errorhandler(500)
def internal_error(error):
    logger.error(f"Internal error: {error}")
    return jsonify({'error': 'Internal server error'}), 500


# ==================== CLEANUP ====================

def cleanup():
    """Cleanup on shutdown"""
    logger.info("Shutting down...")
    scheduler.stop()
    camera.stop_camera()
    logger.info("Shutdown complete")


import atexit
atexit.register(cleanup)


# ==================== MAIN ====================

if __name__ == '__main__':
    try:
        port = int(os.environ.get('PORT', 5000))
        logger.info(f"Starting server on http://0.0.0.0:{port}")
        app.run(host='0.0.0.0', port=port, debug=False, threaded=True)
    except KeyboardInterrupt:
        cleanup()
