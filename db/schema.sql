-- Object Detection System Database Schema

-- System Configuration Table
CREATE TABLE IF NOT EXISTS system_config (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    config_key TEXT UNIQUE NOT NULL,
    config_value TEXT NOT NULL,
    description TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Labels Table
CREATE TABLE IF NOT EXISTS labels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    label_name TEXT UNIQUE NOT NULL,
    label_code TEXT,
    color TEXT DEFAULT '#FF0000',
    is_active INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Models Table
CREATE TABLE IF NOT EXISTS models (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    model_name TEXT NOT NULL,
    model_path TEXT NOT NULL,
    model_type TEXT DEFAULT 'tflite',
    input_width INTEGER DEFAULT 640,
    input_height INTEGER DEFAULT 640,
    is_active INTEGER DEFAULT 0,
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    accuracy REAL,
    description TEXT
);

-- Camera Settings Table
CREATE TABLE IF NOT EXISTS camera_settings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    camera_name TEXT UNIQUE NOT NULL,
    camera_type TEXT NOT NULL, -- 'usb', 'rpi', 'ip', 'dashcam'
    camera_index INTEGER,
    camera_url TEXT,
    resolution_width INTEGER DEFAULT 1280,
    resolution_height INTEGER DEFAULT 720,
    fps INTEGER DEFAULT 20,
    is_active INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ROI (Region of Interest) Table
CREATE TABLE IF NOT EXISTS roi_zones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    camera_id INTEGER NOT NULL,
    zone_name TEXT NOT NULL,
    zone_type TEXT NOT NULL, -- 'polygon', 'circle', 'rectangle'
    coordinates TEXT NOT NULL, -- JSON format
    is_active INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (camera_id) REFERENCES camera_settings(id)
);

-- Detections Table
CREATE TABLE IF NOT EXISTS detections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    camera_id INTEGER,
    label_id INTEGER,
    class_name TEXT NOT NULL,
    confidence REAL NOT NULL,
    bbox_x1 INTEGER,
    bbox_y1 INTEGER,
    bbox_x2 INTEGER,
    bbox_y2 INTEGER,
    image_path TEXT,
    thumbnail_path TEXT,
    detection_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    mode TEXT DEFAULT 'auto', -- 'auto', 'manual'
    verdict TEXT, -- 'OK', 'NOK', 'REVIEW'
    notes TEXT,
    FOREIGN KEY (camera_id) REFERENCES camera_settings(id),
    FOREIGN KEY (label_id) REFERENCES labels(id)
);

-- Detection Schedule Table
CREATE TABLE IF NOT EXISTS detection_schedule (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    schedule_name TEXT NOT NULL,
    interval_seconds INTEGER DEFAULT 10,
    is_active INTEGER DEFAULT 1,
    camera_id INTEGER,
    start_time TIME,
    end_time TIME,
    days_of_week TEXT, -- JSON array like "[1,2,3,4,5]"
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (camera_id) REFERENCES camera_settings(id)
);

-- Audit Log Table
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    action TEXT NOT NULL,
    entity_type TEXT,
    entity_id INTEGER,
    details TEXT,
    user_name TEXT DEFAULT 'system',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Insert default system configuration
INSERT OR IGNORE INTO system_config (config_key, config_value, description) VALUES
    ('auto_detection_interval', '10', 'Auto detection interval in seconds'),
    ('confidence_threshold', '0.45', 'Minimum confidence threshold for detections'),
    ('iou_threshold', '0.45', 'IOU threshold for NMS'),
    ('max_detections', '10', 'Maximum detections per frame'),
    ('save_images', 'true', 'Save detected images'),
    ('image_quality', '85', 'JPEG quality for saved images'),
    ('retention_days', '30', 'Days to retain detection records'),
    ('enable_notifications', 'false', 'Enable email/SMS notifications'),
    ('timezone', 'UTC', 'System timezone');

-- Insert default labels
INSERT OR IGNORE INTO labels (label_name, label_code, color) VALUES
    ('Defect', 'DEF', '#FF0000'),
    ('Good', 'OK', '#00FF00'),
    ('Unknown', 'UNK', '#FFA500');

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_detections_time ON detections(detection_time);
CREATE INDEX IF NOT EXISTS idx_detections_camera ON detections(camera_id);
CREATE INDEX IF NOT EXISTS idx_detections_label ON detections(label_id);
CREATE INDEX IF NOT EXISTS idx_detections_verdict ON detections(verdict);