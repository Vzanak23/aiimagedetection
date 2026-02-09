"""
SQLite Database Manager
Handles all database operations with connection pooling and thread safety
"""

import sqlite3
import json
import logging
from threading import Lock
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)


class SQLiteManager:
    """Thread-safe SQLite database manager"""
    
    def __init__(self, db_path='data/detections.db'):
        self.db_path = db_path
        self.lock = Lock()
        self._init_database()
        logger.info(f"Database initialized at {db_path}")
    
    def _init_database(self):
        """Initialize database with schema"""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        
        schema_path = Path(__file__).parent / 'schema.sql'
        with open(schema_path, 'r') as f:
            schema_sql = f.read()
        
        with self.get_connection() as conn:
            conn.executescript(schema_sql)
            conn.commit()
    
    @contextmanager
    def get_connection(self):
        """Context manager for database connections"""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()
    
    # System Configuration Methods
    def get_config(self, key, default=None):
        """Get configuration value"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute('SELECT config_value FROM system_config WHERE config_key = ?', (key,))
            row = cur.fetchone()
            return row['config_value'] if row else default
    
    def set_config(self, key, value, description=None):
        """Set configuration value"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute('''
                INSERT INTO system_config (config_key, config_value, description, updated_at)
                VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(config_key) DO UPDATE SET
                    config_value = excluded.config_value,
                    description = COALESCE(excluded.description, description),
                    updated_at = CURRENT_TIMESTAMP
            ''', (key, str(value), description))
            conn.commit()
    
    def get_all_config(self):
        """Get all configuration as dictionary"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute('SELECT config_key, config_value, description FROM system_config')
            return {row['config_key']: {
                'value': row['config_value'],
                'description': row['description']
            } for row in cur.fetchall()}
    
    # Label Methods
    def add_label(self, label_name, label_code=None, color='#FF0000'):
        """Add new label"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute('''
                INSERT INTO labels (label_name, label_code, color)
                VALUES (?, ?, ?)
            ''', (label_name, label_code or label_name[:3].upper(), color))
            conn.commit()
            return cur.lastrowid
    
    def get_labels(self, active_only=True):
        """Get all labels"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            query = 'SELECT * FROM labels'
            if active_only:
                query += ' WHERE is_active = 1'
            query += ' ORDER BY label_name'
            cur.execute(query)
            return [dict(row) for row in cur.fetchall()]
    
    def update_label(self, label_id, **kwargs):
        """Update label"""
        valid_fields = ['label_name', 'label_code', 'color', 'is_active']
        updates = {k: v for k, v in kwargs.items() if k in valid_fields}
        
        if not updates:
            return
        
        set_clause = ', '.join(f"{k} = ?" for k in updates.keys())
        values = list(updates.values()) + [label_id]
        
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute(f'UPDATE labels SET {set_clause} WHERE id = ?', values)
            conn.commit()
    
    def delete_label(self, label_id):
        """Soft delete label"""
        self.update_label(label_id, is_active=0)
    
    # Model Methods
    def add_model(self, model_name, model_path, model_type='tflite', 
                  input_width=640, input_height=640, description=None):
        """Add new model"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute('''
                INSERT INTO models (model_name, model_path, model_type, 
                                   input_width, input_height, description)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (model_name, model_path, model_type, input_width, input_height, description))
            conn.commit()
            return cur.lastrowid
    
    def get_models(self):
        """Get all models"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute('SELECT * FROM models ORDER BY uploaded_at DESC')
            return [dict(row) for row in cur.fetchall()]
    
    def get_active_model(self):
        """Get currently active model"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute('SELECT * FROM models WHERE is_active = 1 LIMIT 1')
            row = cur.fetchone()
            return dict(row) if row else None
    
    def set_active_model(self, model_id):
        """Set active model"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute('UPDATE models SET is_active = 0')
            cur.execute('UPDATE models SET is_active = 1 WHERE id = ?', (model_id,))
            conn.commit()
    
    # Camera Methods
    def add_camera(self, camera_name, camera_type, **kwargs):
        """Add new camera"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute('''
                INSERT INTO camera_settings 
                (camera_name, camera_type, camera_index, camera_url, 
                 resolution_width, resolution_height, fps)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                camera_name, camera_type,
                kwargs.get('camera_index'),
                kwargs.get('camera_url'),
                kwargs.get('resolution_width', 1280),
                kwargs.get('resolution_height', 720),
                kwargs.get('fps', 20)
            ))
            conn.commit()
            return cur.lastrowid
    
    def get_cameras(self):
        """Get all cameras"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute('SELECT * FROM camera_settings ORDER BY created_at DESC')
            return [dict(row) for row in cur.fetchall()]
    
    def get_active_camera(self):
        """Get active camera"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute('SELECT * FROM camera_settings WHERE is_active = 1 LIMIT 1')
            row = cur.fetchone()
            return dict(row) if row else None
    
    def set_active_camera(self, camera_id):
        """Set active camera"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute('UPDATE camera_settings SET is_active = 0')
            cur.execute('UPDATE camera_settings SET is_active = 1 WHERE id = ?', (camera_id,))
            conn.commit()
    
    def update_camera(self, camera_id, **kwargs):
        """Update camera settings"""
        valid_fields = ['camera_name', 'camera_type', 'camera_index', 'camera_url',
                       'resolution_width', 'resolution_height', 'fps', 'is_active']
        updates = {k: v for k, v in kwargs.items() if k in valid_fields}
        
        if not updates:
            return
        
        set_clause = ', '.join(f"{k} = ?" for k in updates.keys())
        values = list(updates.values()) + [camera_id]
        
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute(f'UPDATE camera_settings SET {set_clause} WHERE id = ?', values)
            conn.commit()
    
    # ROI Methods
    def add_roi_zone(self, camera_id, zone_name, zone_type, coordinates):
        """Add ROI zone"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            coords_json = json.dumps(coordinates)
            cur.execute('''
                INSERT INTO roi_zones (camera_id, zone_name, zone_type, coordinates)
                VALUES (?, ?, ?, ?)
            ''', (camera_id, zone_name, zone_type, coords_json))
            conn.commit()
            return cur.lastrowid
    
    def get_roi_zones(self, camera_id=None, active_only=True):
        """Get ROI zones"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            query = 'SELECT * FROM roi_zones WHERE 1=1'
            params = []
            
            if camera_id:
                query += ' AND camera_id = ?'
                params.append(camera_id)
            
            if active_only:
                query += ' AND is_active = 1'
            
            cur.execute(query, params)
            zones = []
            for row in cur.fetchall():
                zone = dict(row)
                zone['coordinates'] = json.loads(zone['coordinates'])
                zones.append(zone)
            return zones
    
    def delete_roi_zone(self, zone_id):
        """Delete ROI zone"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute('UPDATE roi_zones SET is_active = 0 WHERE id = ?', (zone_id,))
            conn.commit()
    
    # Detection Methods
    def add_detection(self, camera_id, class_name, confidence, bbox, 
                     image_path=None, thumbnail_path=None, mode='auto', 
                     verdict=None, notes=None, label_id=None):
        """Add detection record"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute('''
                INSERT INTO detections 
                (camera_id, label_id, class_name, confidence, 
                 bbox_x1, bbox_y1, bbox_x2, bbox_y2,
                 image_path, thumbnail_path, mode, verdict, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                camera_id, label_id, class_name, confidence,
                bbox[0], bbox[1], bbox[2], bbox[3],
                image_path, thumbnail_path, mode, verdict, notes
            ))
            conn.commit()
            return cur.lastrowid
    
    def get_detections(self, start_date=None, end_date=None, camera_id=None,
                      label_filter=None, verdict=None, limit=100):
        """Get detection records with filters"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            query = '''
                SELECT d.*, c.camera_name, l.label_name, l.color as label_color
                FROM detections d
                LEFT JOIN camera_settings c ON d.camera_id = c.id
                LEFT JOIN labels l ON d.label_id = l.id
                WHERE 1=1
            '''
            params = []
            
            if start_date:
                query += ' AND DATE(d.detection_time) >= ?'
                params.append(start_date)
            
            if end_date:
                query += ' AND DATE(d.detection_time) <= ?'
                params.append(end_date)
            
            if camera_id:
                query += ' AND d.camera_id = ?'
                params.append(camera_id)
            
            if label_filter:
                query += ' AND d.class_name LIKE ?'
                params.append(f'%{label_filter}%')
            
            if verdict:
                query += ' AND d.verdict = ?'
                params.append(verdict)
            
            query += ' ORDER BY d.detection_time DESC LIMIT ?'
            params.append(limit)
            
            cur.execute(query, params)
            return [dict(row) for row in cur.fetchall()]
    
    def update_detection_verdict(self, detection_id, verdict, notes=None):
        """Update detection verdict"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute('''
                UPDATE detections 
                SET verdict = ?, notes = COALESCE(?, notes)
                WHERE id = ?
            ''', (verdict, notes, detection_id))
            conn.commit()
    
    def get_detection_stats(self, start_date=None, end_date=None):
        """Get detection statistics"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            query = '''
                SELECT 
                    COUNT(*) as total,
                    COUNT(DISTINCT class_name) as unique_classes,
                    SUM(CASE WHEN mode = 'auto' THEN 1 ELSE 0 END) as auto_count,
                    SUM(CASE WHEN mode = 'manual' THEN 1 ELSE 0 END) as manual_count,
                    SUM(CASE WHEN verdict = 'OK' THEN 1 ELSE 0 END) as ok_count,
                    SUM(CASE WHEN verdict = 'NOK' THEN 1 ELSE 0 END) as nok_count,
                    AVG(confidence) as avg_confidence
                FROM detections
                WHERE 1=1
            '''
            params = []
            
            if start_date:
                query += ' AND DATE(detection_time) >= ?'
                params.append(start_date)
            
            if end_date:
                query += ' AND DATE(detection_time) <= ?'
                params.append(end_date)
            
            cur.execute(query, params)
            return dict(cur.fetchone())
    
    # Schedule Methods
    def add_schedule(self, schedule_name, interval_seconds, camera_id=None,
                    start_time=None, end_time=None, days_of_week=None):
        """Add detection schedule"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute('''
                INSERT INTO detection_schedule 
                (schedule_name, interval_seconds, camera_id, start_time, end_time, days_of_week)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                schedule_name, interval_seconds, camera_id,
                start_time, end_time,
                json.dumps(days_of_week) if days_of_week else None
            ))
            conn.commit()
            return cur.lastrowid
    
    def get_active_schedules(self):
        """Get active schedules"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute('SELECT * FROM detection_schedule WHERE is_active = 1')
            schedules = []
            for row in cur.fetchall():
                schedule = dict(row)
                if schedule['days_of_week']:
                    schedule['days_of_week'] = json.loads(schedule['days_of_week'])
                schedules.append(schedule)
            return schedules
    
    # Audit Log
    def log_action(self, action, entity_type=None, entity_id=None, details=None, user_name='system'):
        """Log system action"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute('''
                INSERT INTO audit_log (action, entity_type, entity_id, details, user_name)
                VALUES (?, ?, ?, ?, ?)
            ''', (action, entity_type, entity_id, details, user_name))
            conn.commit()
    
    def cleanup_old_records(self, days=30):
        """Clean up old detection records"""
        with self.lock, self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute('''
                DELETE FROM detections 
                WHERE detection_time < datetime('now', '-' || ? || ' days')
            ''', (days,))
            deleted = cur.rowcount
            conn.commit()
            logger.info(f"Cleaned up {deleted} old detection records")
            return deleted