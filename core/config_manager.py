"""
Configuration Manager
Handles system configuration from database
"""

import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


class ConfigManager:
    """Manages system configuration"""
    
    def __init__(self, db_manager):
        self.db = db_manager
        self._cache = {}
        self._load_config()
    
    def _load_config(self):
        """Load configuration from database into cache"""
        try:
            config = self.db.get_all_config()
            self._cache = {k: self._parse_value(v['value']) for k, v in config.items()}
            logger.info(f"Loaded {len(self._cache)} configuration items")
        except Exception as e:
            logger.error(f"Failed to load configuration: {e}")
            self._set_defaults()
    
    def _parse_value(self, value: str) -> Any:
        """Parse string value to appropriate type"""
        if value.lower() == 'true':
            return True
        elif value.lower() == 'false':
            return False
        elif value.isdigit():
            return int(value)
        else:
            try:
                return float(value)
            except ValueError:
                return value
    
    def _set_defaults(self):
        """Set default configuration values"""
        self._cache = {
            'auto_detection_interval': 10,
            'confidence_threshold': 0.45,
            'iou_threshold': 0.45,
            'max_detections': 10,
            'save_images': True,
            'image_quality': 85,
            'retention_days': 30,
            'enable_notifications': False,
            'timezone': 'UTC'
        }
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value"""
        return self._cache.get(key, default)
    
    def set(self, key: str, value: Any, description: str = None):
        """Set configuration value"""
        try:
            self.db.set_config(key, value, description)
            self._cache[key] = value
            logger.info(f"Updated config: {key} = {value}")
        except Exception as e:
            logger.error(f"Failed to set config {key}: {e}")
    
    def get_all(self) -> Dict[str, Any]:
        """Get all configuration"""
        return self._cache.copy()
    
    def reload(self):
        """Reload configuration from database"""
        self._load_config()
    
    # Convenience properties
    @property
    def auto_detection_interval(self) -> int:
        return self.get('auto_detection_interval', 10)
    
    @property
    def confidence_threshold(self) -> float:
        return self.get('confidence_threshold', 0.45)
    
    @property
    def iou_threshold(self) -> float:
        return self.get('iou_threshold', 0.45)
    
    @property
    def max_detections(self) -> int:
        return self.get('max_detections', 10)
    
    @property
    def save_images(self) -> bool:
        return self.get('save_images', True)
    
    @property
    def image_quality(self) -> int:
        return self.get('image_quality', 85)