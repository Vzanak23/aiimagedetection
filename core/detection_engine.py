"""
Detection Engine
Coordinates camera, model, and ROI for detection
"""

import logging
import cv2
import numpy as np
from typing import List, Dict, Optional
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)


class DetectionEngine:
    """Main detection engine coordinating all components"""
    
    def __init__(self, camera_manager, model_manager, roi_manager, 
                 config_manager, db_manager):
        self.camera = camera_manager
        self.model = model_manager
        self.roi = roi_manager
        self.config = config_manager
        self.db = db_manager
        
        self.detection_enabled = False
        self.save_detections = True
        
        # Ensure output directories exist
        Path('uploads/images').mkdir(parents=True, exist_ok=True)
        Path('uploads/images/thumbnails').mkdir(parents=True, exist_ok=True)
    
    def enable_detection(self, enabled: bool = True):
        """Enable or disable automatic detection"""
        self.detection_enabled = enabled
        logger.info(f"Detection {'enabled' if enabled else 'disabled'}")
    
    def detect_frame(self, frame: Optional[np.ndarray] = None, 
                     save: bool = True) -> List[Dict]:
        """
        Run detection on a frame
        
        Args:
            frame: Input frame (if None, capture from camera)
            save: Whether to save detections to database
        
        Returns:
            List of detections
        """
        try:
            # Get frame from camera if not provided
            if frame is None:
                frame = self.camera.get_frame()
                if frame is None:
                    logger.warning("No frame available from camera")
                    return []
            
            # Run model detection
            confidence_threshold = self.config.confidence_threshold
            detections = self.model.detect(frame, confidence_threshold)
            
            # Filter by ROI
            if self.roi.roi_zones:
                detections = self.roi.filter_detections(detections)
            
            # Save detections if requested
            if save and self.save_detections and detections:
                camera_config = self.camera.current_camera_config
                camera_id = camera_config['id'] if camera_config else None
                
                for det in detections:
                    self._save_detection(frame, det, camera_id, mode='auto')
            
            return detections
            
        except Exception as e:
            logger.error(f"Detection failed: {e}")
            return []
    
    def manual_capture(self) -> Dict:
        """Manually capture and detect"""
        try:
            frame = self.camera.get_frame()
            if frame is None:
                return {'error': 'No frame available', 'detections': []}
            
            detections = self.detect_frame(frame, save=True)
            
            # Change mode to manual for these detections
            # (This is simplified - in production you'd track detection IDs)
            
            return {
                'detections': detections,
                'frame_shape': frame.shape,
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Manual capture failed: {e}")
            return {'error': str(e), 'detections': []}
    
    def _save_detection(self, frame: np.ndarray, detection: Dict, 
                       camera_id: Optional[int], mode: str = 'auto'):
        """Save detection to database and disk"""
        try:
            # Extract detection info
            bbox = detection['box']
            x1, y1, x2, y2 = bbox
            
            # Crop detection area
            crop = frame[y1:y2, x1:x2]
            
            # Generate filename
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
            filename = f"detection_{timestamp}.jpg"
            thumb_filename = f"thumb_{timestamp}.jpg"
            
            # Save full image
            image_path = f"uploads/images/{filename}"
            quality = self.config.image_quality
            cv2.imwrite(image_path, crop, [cv2.IMWRITE_JPEG_QUALITY, quality])
            
            # Save thumbnail
            thumb_size = (150, 150)
            thumbnail = cv2.resize(crop, thumb_size)
            thumb_path = f"uploads/images/thumbnails/{thumb_filename}"
            cv2.imwrite(thumb_path, thumbnail, [cv2.IMWRITE_JPEG_QUALITY, 70])
            
            # Save to database
            self.db.add_detection(
                camera_id=camera_id,
                class_name=detection['label'],
                confidence=detection['confidence'],
                bbox=bbox,
                image_path=image_path,
                thumbnail_path=thumb_path,
                mode=mode,
                label_id=detection.get('class_id')
            )
            
            logger.debug(f"Saved detection: {detection['label']} ({detection['confidence']:.2f})")
            
        except Exception as e:
            logger.error(f"Failed to save detection: {e}")
    
    def get_frame_with_detections(self, draw_roi: bool = True, 
                                  draw_boxes: bool = True) -> Optional[np.ndarray]:
        """Get current frame with overlaid detections and ROI"""
        try:
            frame = self.camera.get_frame()
            if frame is None:
                return None
            
            drawn = frame.copy()
            
            # Draw ROI zones
            if draw_roi and self.roi.roi_zones:
                drawn = self.roi.draw_zones(drawn, color=(0, 255, 0), thickness=2)
            
            # Run detection and draw boxes
            if draw_boxes and self.detection_enabled:
                detections = self.model.detect(frame, self.config.confidence_threshold)
                
                # Filter by ROI
                if self.roi.roi_zones:
                    detections = self.roi.filter_detections(detections)
                
                # Draw detection boxes
                for det in detections:
                    x1, y1, x2, y2 = det['box']
                    label = det['label']
                    conf = det['confidence']
                    
                    # Draw box
                    cv2.rectangle(drawn, (x1, y1), (x2, y2), (0, 0, 255), 2)
                    
                    # Draw label
                    label_text = f"{label} {conf:.2f}"
                    cv2.putText(drawn, label_text, (x1, max(15, y1 - 10)),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            
            return drawn
            
        except Exception as e:
            logger.error(f"Failed to get frame with detections: {e}")
            return None
    
    def process_uploaded_image(self, image_data: bytes) -> Dict:
        """Process uploaded image file"""
        try:
            # Decode image
            nparr = np.frombuffer(image_data, np.uint8)
            frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            
            if frame is None:
                return {'error': 'Invalid image data', 'detections': []}
            
            # Run detection
            detections = self.model.detect(frame, self.config.confidence_threshold)
            
            # Calculate inference time (already done in model, but we'll measure total)
            import time
            start = time.time()
            detections = self.model.detect(frame, self.config.confidence_threshold)
            inference_time = (time.time() - start) * 1000
            
            return {
                'detections': detections,
                'inference_ms': inference_time,
                'image_shape': frame.shape
            }
            
        except Exception as e:
            logger.error(f"Failed to process uploaded image: {e}")
            return {'error': str(e), 'detections': []}
    
    def get_stats(self) -> Dict:
        """Get detection statistics"""
        return {
            'detection_enabled': self.detection_enabled,
            'save_detections': self.save_detections,
            'camera_running': self.camera.is_running(),
            'model_loaded': self.model.interpreter is not None,
            'roi_zones': len(self.roi.roi_zones),
            'confidence_threshold': self.config.confidence_threshold,
            'auto_interval': self.config.auto_detection_interval
        }