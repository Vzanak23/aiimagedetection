"""
Label Manager
Manages detection labels/classes
"""

import logging
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


class LabelManager:
    """Manages detection labels"""
    
    def __init__(self, db_manager):
        self.db = db_manager
        self._labels_cache = []
        self._labels_dict = {}
        self.reload()
    
    def reload(self):
        """Reload labels from database"""
        try:
            self._labels_cache = self.db.get_labels(active_only=True)
            self._labels_dict = {label['label_name']: label for label in self._labels_cache}
            logger.info(f"Loaded {len(self._labels_cache)} active labels")
        except Exception as e:
            logger.error(f"Failed to load labels: {e}")
            self._labels_cache = []
            self._labels_dict = {}
    
    def get_all(self) -> List[Dict]:
        """Get all labels"""
        return self._labels_cache.copy()
    
    def get_label_names(self) -> List[str]:
        """Get list of label names"""
        return [label['label_name'] for label in self._labels_cache]
    
    def get_label_by_name(self, name: str) -> Optional[Dict]:
        """Get label by name"""
        return self._labels_dict.get(name)
    
    def get_label_by_id(self, label_id: int) -> Optional[Dict]:
        """Get label by ID"""
        for label in self._labels_cache:
            if label['id'] == label_id:
                return label
        return None
    
    def add_label(self, label_name: str, label_code: str = None, color: str = '#FF0000') -> int:
        """Add new label"""
        try:
            label_id = self.db.add_label(label_name, label_code, color)
            self.reload()
            logger.info(f"Added label: {label_name}")
            return label_id
        except Exception as e:
            logger.error(f"Failed to add label {label_name}: {e}")
            raise
    
    def update_label(self, label_id: int, **kwargs):
        """Update label"""
        try:
            self.db.update_label(label_id, **kwargs)
            self.reload()
            logger.info(f"Updated label ID {label_id}")
        except Exception as e:
            logger.error(f"Failed to update label {label_id}: {e}")
            raise
    
    def delete_label(self, label_id: int):
        """Delete label (soft delete)"""
        try:
            self.db.delete_label(label_id)
            self.reload()
            logger.info(f"Deleted label ID {label_id}")
        except Exception as e:
            logger.error(f"Failed to delete label {label_id}: {e}")
            raise
    
    def get_color(self, label_name: str) -> str:
        """Get color for label"""
        label = self.get_label_by_name(label_name)
        return label['color'] if label else '#FF0000'
    
    def __len__(self):
        return len(self._labels_cache)
    
    def __getitem__(self, index):
        if isinstance(index, int):
            return self._labels_cache[index]['label_name'] if index < len(self._labels_cache) else 'Unknown'
        elif isinstance(index, str):
            return self.get_label_by_name(index)