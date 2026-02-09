"""
Camera Manager
Handles camera initialization and frame capture
"""

import logging
import cv2
import numpy as np
from threading import Thread, Lock
from typing import Optional, Tuple
import time

logger = logging.getLogger(__name__)


class CameraManager:
    """Manages camera capture"""
    
    def __init__(self, db_manager):
        self.db = db_manager
        self.camera = None
        self.current_camera_config = None
        self.frame_lock = Lock()
        self.current_frame = None
        self.running = False
        self.capture_thread = None
        
        # Initialize camera from database
        self._init_camera()
    
    def _init_camera(self):
        """Initialize camera from database configuration"""
        try:
            camera_config = self.db.get_active_camera()
            if camera_config:
                self.start_camera(camera_config)
            else:
                logger.warning("No active camera configured")
        except Exception as e:
            logger.error(f"Failed to initialize camera: {e}")
    
    def start_camera(self, camera_config: dict) -> bool:
        """Start camera with given configuration"""
        try:
            # Stop existing camera if running
            if self.running:
                self.stop_camera()
            
            self.current_camera_config = camera_config
            camera_type = camera_config['camera_type']
            
            if camera_type == 'usb' or camera_type == 'dashcam':
                # USB camera or dashcam
                camera_index = camera_config.get('camera_index', 0)
                self.camera = cv2.VideoCapture(camera_index)
                
            elif camera_type == 'rpi':
                # Raspberry Pi camera
                try:
                    from picamera2 import Picamera2
                    self.camera = Picamera2()
                    config = self.camera.create_preview_configuration(
                        main={"size": (camera_config['resolution_width'], 
                                      camera_config['resolution_height'])}
                    )
                    self.camera.configure(config)
                    self.camera.start()
                    logger.info("Raspberry Pi camera started")
                    self.running = True
                    self.capture_thread = Thread(target=self._capture_loop_rpi, daemon=True)
                    self.capture_thread.start()
                    return True
                    
                except ImportError:
                    logger.warning("picamera2 not available, falling back to cv2")
                    self.camera = cv2.VideoCapture(0)
                    
            elif camera_type == 'ip':
                # IP camera (RTSP/HTTP)
                camera_url = camera_config.get('camera_url', '')
                if not camera_url:
                    logger.error("IP camera URL not provided")
                    return False
                self.camera = cv2.VideoCapture(camera_url)
                
            else:
                logger.error(f"Unknown camera type: {camera_type}")
                return False
            
            # Configure camera settings (for OpenCV cameras)
            if isinstance(self.camera, cv2.VideoCapture):
                if not self.camera.isOpened():
                    logger.error("Failed to open camera")
                    return False
                
                self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, camera_config['resolution_width'])
                self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, camera_config['resolution_height'])
                self.camera.set(cv2.CAP_PROP_FPS, camera_config['fps'])
                
                logger.info(f"Camera started: {camera_config['camera_name']}")
                
                # Start capture thread
                self.running = True
                self.capture_thread = Thread(target=self._capture_loop, daemon=True)
                self.capture_thread.start()
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to start camera: {e}")
            return False
    
    def _capture_loop(self):
        """Continuous capture loop for OpenCV cameras"""
        fps = self.current_camera_config.get('fps', 20)
        frame_delay = 1.0 / fps
        
        while self.running:
            try:
                ret, frame = self.camera.read()
                if ret:
                    with self.frame_lock:
                        self.current_frame = frame.copy()
                else:
                    logger.warning("Failed to read frame")
                    time.sleep(0.1)
                    
            except Exception as e:
                logger.error(f"Capture error: {e}")
                time.sleep(0.1)
            
            time.sleep(frame_delay)
    
    def _capture_loop_rpi(self):
        """Continuous capture loop for Raspberry Pi camera"""
        while self.running:
            try:
                frame = self.camera.capture_array()
                # Convert RGB to BGR for OpenCV compatibility
                frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
                with self.frame_lock:
                    self.current_frame = frame.copy()
                time.sleep(0.05)
                    
            except Exception as e:
                logger.error(f"RPi capture error: {e}")
                time.sleep(0.1)
    
    def get_frame(self) -> Optional[np.ndarray]:
        """Get current frame"""
        with self.frame_lock:
            if self.current_frame is not None:
                return self.current_frame.copy()
        return None
    
    def capture_image(self) -> Optional[np.ndarray]:
        """Capture a single image"""
        return self.get_frame()
    
    def stop_camera(self):
        """Stop camera capture"""
        self.running = False
        
        if self.capture_thread:
            self.capture_thread.join(timeout=2.0)
        
        if self.camera:
            if isinstance(self.camera, cv2.VideoCapture):
                self.camera.release()
            else:
                # For Raspberry Pi camera
                try:
                    self.camera.stop()
                except:
                    pass
            
            self.camera = None
            logger.info("Camera stopped")
    
    def is_running(self) -> bool:
        """Check if camera is running"""
        return self.running and self.camera is not None
    
    def get_camera_info(self) -> dict:
        """Get current camera information"""
        if self.current_camera_config:
            return {
                'name': self.current_camera_config['camera_name'],
                'type': self.current_camera_config['camera_type'],
                'resolution': f"{self.current_camera_config['resolution_width']}x{self.current_camera_config['resolution_height']}",
                'fps': self.current_camera_config['fps'],
                'running': self.is_running()
            }
        return {
            'name': 'No camera',
            'type': 'none',
            'resolution': '0x0',
            'fps': 0,
            'running': False
        }
    
    def switch_camera(self, camera_id: int) -> bool:
        """Switch to different camera"""
        try:
            # Get camera config
            cameras = self.db.get_cameras()
            camera_config = None
            
            for cam in cameras:
                if cam['id'] == camera_id:
                    camera_config = cam
                    break
            
            if not camera_config:
                logger.error(f"Camera ID {camera_id} not found")
                return False
            
            # Set as active in database
            self.db.set_active_camera(camera_id)
            
            # Start camera
            return self.start_camera(camera_config)
            
        except Exception as e:
            logger.error(f"Failed to switch camera: {e}")
            return False
    
    def test_camera(self, camera_config: dict) -> Tuple[bool, str]:
        """Test camera connection"""
        try:
            camera_type = camera_config['camera_type']
            
            if camera_type == 'usb' or camera_type == 'dashcam':
                test_cam = cv2.VideoCapture(camera_config.get('camera_index', 0))
                if test_cam.isOpened():
                    ret, _ = test_cam.read()
                    test_cam.release()
                    return (True, "Camera accessible") if ret else (False, "Cannot read from camera")
                else:
                    return (False, "Cannot open camera")
                    
            elif camera_type == 'ip':
                camera_url = camera_config.get('camera_url', '')
                if not camera_url:
                    return (False, "No camera URL provided")
                
                test_cam = cv2.VideoCapture(camera_url)
                if test_cam.isOpened():
                    ret, _ = test_cam.read()
                    test_cam.release()
                    return (True, "IP camera accessible") if ret else (False, "Cannot read from IP camera")
                else:
                    return (False, "Cannot connect to IP camera")
                    
            elif camera_type == 'rpi':
                try:
                    from picamera2 import Picamera2
                    return (True, "Raspberry Pi camera module available")
                except ImportError:
                    return (False, "picamera2 not installed")
            
            return (False, "Unknown camera type")
            
        except Exception as e:
            return (False, f"Test failed: {str(e)}")
    
    def __del__(self):
        """Cleanup on deletion"""
        self.stop_camera()