"""
ROI Manager
Handles region of interest (ROI) zones for detection
"""

import logging
import cv2
import numpy as np
from typing import List, Dict, Tuple

logger = logging.getLogger(__name__)


class ROIManager:
    """Manages ROI zones for detection filtering"""
    
    def __init__(self, db_manager):
        self.db = db_manager
        self.roi_zones = []
        self.current_camera_id = None
    
    def load_roi_zones(self, camera_id: int):
        """Load ROI zones for specific camera"""
        try:
            self.roi_zones = self.db.get_roi_zones(camera_id=camera_id, active_only=True)
            self.current_camera_id = camera_id
            logger.info(f"Loaded {len(self.roi_zones)} ROI zones for camera {camera_id}")
        except Exception as e:
            logger.error(f"Failed to load ROI zones: {e}")
            self.roi_zones = []
    
    def add_zone(self, camera_id: int, zone_name: str, zone_type: str, 
                 coordinates: List) -> int:
        """
        Add new ROI zone
        
        Args:
            camera_id: Camera ID
            zone_name: Name of the zone
            zone_type: 'polygon', 'circle', 'rectangle'
            coordinates: List of coordinates
                - polygon: [[x1,y1], [x2,y2], ...]
                - circle: [[center_x, center_y], radius]
                - rectangle: [[x1, y1], [x2, y2]]
        """
        try:
            zone_id = self.db.add_roi_zone(camera_id, zone_name, zone_type, coordinates)
            logger.info(f"Added ROI zone: {zone_name} (ID: {zone_id})")
            
            if camera_id == self.current_camera_id:
                self.load_roi_zones(camera_id)
            
            return zone_id
            
        except Exception as e:
            logger.error(f"Failed to add ROI zone: {e}")
            raise
    
    def delete_zone(self, zone_id: int):
        """Delete ROI zone"""
        try:
            self.db.delete_roi_zone(zone_id)
            logger.info(f"Deleted ROI zone ID: {zone_id}")
            
            if self.current_camera_id:
                self.load_roi_zones(self.current_camera_id)
                
        except Exception as e:
            logger.error(f"Failed to delete ROI zone: {e}")
            raise
    
    def point_in_roi(self, point: Tuple[int, int], zone: Dict) -> bool:
        """Check if point is inside ROI zone"""
        x, y = point
        zone_type = zone['zone_type']
        coords = zone['coordinates']
        
        if zone_type == 'rectangle':
            x1, y1 = coords[0]
            x2, y2 = coords[1]
            return x1 <= x <= x2 and y1 <= y <= y2
            
        elif zone_type == 'circle':
            center_x, center_y = coords[0]
            radius = coords[1]
            distance = np.sqrt((x - center_x)**2 + (y - center_y)**2)
            return distance <= radius
            
        elif zone_type == 'polygon':
            # Use OpenCV point in polygon test
            pts = np.array(coords, dtype=np.int32)
            result = cv2.pointPolygonTest(pts, (float(x), float(y)), False)
            return result >= 0
        
        return False
    
    def detection_in_roi(self, bbox: List[int]) -> bool:
        """
        Check if detection bounding box intersects with any ROI zone
        
        Args:
            bbox: [x1, y1, x2, y2]
        
        Returns:
            True if detection is in at least one ROI zone, or if no zones defined
        """
        if not self.roi_zones:
            return True  # No ROI zones means all detections are valid
        
        # Get bbox center point
        center_x = (bbox[0] + bbox[2]) // 2
        center_y = (bbox[1] + bbox[3]) // 2
        
        # Check if center is in any zone
        for zone in self.roi_zones:
            if self.point_in_roi((center_x, center_y), zone):
                return True
        
        return False
    
    def filter_detections(self, detections: List[Dict]) -> List[Dict]:
        """Filter detections based on ROI zones"""
        if not self.roi_zones:
            return detections  # No filtering if no zones defined
        
        filtered = []
        for det in detections:
            if self.detection_in_roi(det['box']):
                filtered.append(det)
        
        logger.debug(f"Filtered detections: {len(detections)} -> {len(filtered)}")
        return filtered
    
    def draw_zones(self, image: np.ndarray, color: Tuple[int, int, int] = (0, 255, 0), 
                   thickness: int = 2) -> np.ndarray:
        """Draw ROI zones on image"""
        img = image.copy()
        
        for zone in self.roi_zones:
            zone_type = zone['zone_type']
            coords = zone['coordinates']
            zone_name = zone['zone_name']
            
            if zone_type == 'rectangle':
                x1, y1 = coords[0]
                x2, y2 = coords[1]
                cv2.rectangle(img, (x1, y1), (x2, y2), color, thickness)
                cv2.putText(img, zone_name, (x1, y1 - 10), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
                
            elif zone_type == 'circle':
                center_x, center_y = coords[0]
                radius = coords[1]
                cv2.circle(img, (center_x, center_y), radius, color, thickness)
                cv2.putText(img, zone_name, (center_x - 30, center_y - radius - 10),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
                
            elif zone_type == 'polygon':
                pts = np.array(coords, dtype=np.int32)
                cv2.polylines(img, [pts], isClosed=True, color=color, thickness=thickness)
                # Put text at first point
                if len(coords) > 0:
                    cv2.putText(img, zone_name, tuple(coords[0]),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        
        return img
    
    def get_zones(self) -> List[Dict]:
        """Get all ROI zones for current camera"""
        return self.roi_zones.copy()