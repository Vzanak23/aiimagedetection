"""
Model Manager
Handles TFLite model loading and inference
"""

import logging
import numpy as np
from pathlib import Path
from typing import List, Dict, Tuple, Optional
import time

try:
    import tflite_runtime.interpreter as tflite
except ImportError:
    try:
        import tensorflow.lite as tflite
    except ImportError:
        tflite = None
        logging.warning("TFLite not available. Install with: pip install tflite-runtime")

logger = logging.getLogger(__name__)


class ModelManager:
    """Manages TFLite model loading and inference"""
    
    def __init__(self, db_manager, label_manager):
        self.db = db_manager
        self.label_manager = label_manager
        self.interpreter = None
        self.input_details = None
        self.output_details = None
        self.input_shape = None
        self.current_model = None
        
        # Load active model
        self._load_active_model()
    
    def _load_active_model(self):
        """Load the active model from database"""
        try:
            model_info = self.db.get_active_model()
            if model_info:
                self.load_model(model_info['model_path'])
                self.current_model = model_info
                logger.info(f"Loaded active model: {model_info['model_name']}")
            else:
                logger.warning("No active model found in database")
        except Exception as e:
            logger.error(f"Failed to load active model: {e}")
    
    def load_model(self, model_path: str) -> bool:
        """Load TFLite model"""
        if tflite is None:
            logger.error("TFLite not available")
            return False
        
        try:
            if not Path(model_path).exists():
                logger.error(f"Model file not found: {model_path}")
                return False
            
            # Load TFLite model
            self.interpreter = tflite.Interpreter(model_path=model_path)
            self.interpreter.allocate_tensors()
            
            # Get input and output details
            self.input_details = self.interpreter.get_input_details()
            self.output_details = self.interpreter.get_output_details()
            
            # Get input shape
            self.input_shape = self.input_details[0]['shape']
            
            logger.info(f"Model loaded: {model_path}")
            logger.info(f"Input shape: {self.input_shape}")
            logger.info(f"Output tensors: {len(self.output_details)}")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            return False
    
    def preprocess_image(self, image: np.ndarray) -> np.ndarray:
        """Preprocess image for model input"""
        if self.input_shape is None:
            raise ValueError("Model not loaded")
        
        # Get target dimensions
        input_height = self.input_shape[1]
        input_width = self.input_shape[2]
        
        # Resize image
        import cv2
        resized = cv2.resize(image, (input_width, input_height))
        
        # Normalize to [0, 1] if float32 expected
        if self.input_details[0]['dtype'] == np.float32:
            resized = resized.astype(np.float32) / 255.0
        
        # Add batch dimension
        input_data = np.expand_dims(resized, axis=0)
        
        return input_data
    
    def detect(self, image: np.ndarray, confidence_threshold: float = 0.5) -> List[Dict]:
        """
        Run detection on image
        Returns list of detections with format:
        [{'label': str, 'confidence': float, 'box': [x1, y1, x2, y2]}, ...]
        """
        if self.interpreter is None:
            logger.warning("Model not loaded")
            return []
        
        try:
            # Preprocess image
            input_data = self.preprocess_image(image)
            
            # Run inference
            self.interpreter.set_tensor(self.input_details[0]['index'], input_data)
            
            start_time = time.time()
            self.interpreter.invoke()
            inference_time = (time.time() - start_time) * 1000  # ms
            
            # Get outputs
            detections = self._parse_output(image.shape, confidence_threshold)
            
            logger.debug(f"Inference time: {inference_time:.2f}ms, Detections: {len(detections)}")
            
            return detections
            
        except Exception as e:
            logger.error(f"Detection failed: {e}")
            return []
    
    def _parse_output(self, image_shape: Tuple, confidence_threshold: float) -> List[Dict]:
        """Parse model output to detection list"""
        detections = []
        
        try:
            # Common output formats:
            # 1. boxes, classes, scores, num_detections (TF Object Detection API)
            # 2. Single output with [batch, num_det, 6] where 6 = [x1,y1,x2,y2,conf,class]
            
            if len(self.output_details) >= 4:
                # Format 1: TF Object Detection API
                boxes = self.interpreter.get_tensor(self.output_details[0]['index'])[0]
                classes = self.interpreter.get_tensor(self.output_details[1]['index'])[0]
                scores = self.interpreter.get_tensor(self.output_details[2]['index'])[0]
                num_detections = int(self.interpreter.get_tensor(self.output_details[3]['index'])[0])
                
                height, width = image_shape[:2]
                
                for i in range(num_detections):
                    if scores[i] >= confidence_threshold:
                        # Boxes are in [ymin, xmin, ymax, xmax] format normalized [0, 1]
                        ymin, xmin, ymax, xmax = boxes[i]
                        
                        x1 = int(xmin * width)
                        y1 = int(ymin * height)
                        x2 = int(xmax * width)
                        y2 = int(ymax * height)
                        
                        class_id = int(classes[i])
                        confidence = float(scores[i])
                        
                        label = self.label_manager[class_id] if class_id < len(self.label_manager) else f'Class_{class_id}'
                        
                        detections.append({
                            'label': label,
                            'confidence': confidence,
                            'box': [x1, y1, x2, y2],
                            'class_id': class_id
                        })
            
            else:
                # Format 2: Single output tensor
                output_data = self.interpreter.get_tensor(self.output_details[0]['index'])[0]
                
                height, width = image_shape[:2]
                
                for det in output_data:
                    if len(det) >= 6:
                        x1, y1, x2, y2, confidence, class_id = det[:6]
                        
                        if confidence >= confidence_threshold:
                            # Convert normalized to pixel coordinates if needed
                            if x1 <= 1.0:  # Normalized coordinates
                                x1 = int(x1 * width)
                                x2 = int(x2 * width)
                                y1 = int(y1 * height)
                                y2 = int(y2 * height)
                            
                            class_id = int(class_id)
                            label = self.label_manager[class_id] if class_id < len(self.label_manager) else f'Class_{class_id}'
                            
                            detections.append({
                                'label': label,
                                'confidence': float(confidence),
                                'box': [int(x1), int(y1), int(x2), int(y2)],
                                'class_id': class_id
                            })
        
        except Exception as e:
            logger.error(f"Failed to parse model output: {e}")
        
        return detections
    
    def get_model_info(self) -> Dict:
        """Get current model information"""
        if self.current_model:
            return {
                'model_name': self.current_model['model_name'],
                'model_path': self.current_model['model_path'],
                'input_size': [self.input_shape[1], self.input_shape[2]] if self.input_shape is not None else [640, 640],
                'model_type': self.current_model.get('model_type', 'tflite'),
                'loaded': self.interpreter is not None
            }
        return {
            'model_name': 'No model loaded',
            'model_path': '',
            'input_size': [640, 640],
            'model_type': 'tflite',
            'loaded': False
        }
    
    def upload_model(self, file_path: str, model_name: str, description: str = None) -> int:
        """Upload and register new model"""
        try:
            # Test load the model first
            test_interpreter = tflite.Interpreter(model_path=file_path)
            test_interpreter.allocate_tensors()
            input_details = test_interpreter.get_input_details()
            input_shape = input_details[0]['shape']
            
            # Add to database
            model_id = self.db.add_model(
                model_name=model_name,
                model_path=file_path,
                model_type='tflite',
                input_width=input_shape[2],
                input_height=input_shape[1],
                description=description
            )
            
            logger.info(f"Model uploaded: {model_name} (ID: {model_id})")
            return model_id
            
        except Exception as e:
            logger.error(f"Failed to upload model: {e}")
            raise
    
    def set_active_model(self, model_id: int) -> bool:
        """Set active model"""
        try:
            model_info = None
            for model in self.db.get_models():
                if model['id'] == model_id:
                    model_info = model
                    break
            
            if not model_info:
                logger.error(f"Model ID {model_id} not found")
                return False
            
            # Load the model
            if self.load_model(model_info['model_path']):
                self.db.set_active_model(model_id)
                self.current_model = model_info
                logger.info(f"Active model set to: {model_info['model_name']}")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Failed to set active model: {e}")
            return False