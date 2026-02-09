"""
Detection Scheduler
Handles automatic detection scheduling
"""

import logging
from threading import Thread, Event
from datetime import datetime, time as dt_time
import time

logger = logging.getLogger(__name__)


class DetectionScheduler:
    """Manages scheduled automatic detections"""
    
    def __init__(self, detection_engine, config_manager, db_manager):
        self.engine = detection_engine
        self.config = config_manager
        self.db = db_manager
        
        self.running = False
        self.scheduler_thread = None
        self.stop_event = Event()
        
        self.schedules = []
    
    def start(self):
        """Start the scheduler"""
        if self.running:
            logger.warning("Scheduler already running")
            return
        
        self.running = True
        self.stop_event.clear()
        
        # Load schedules from database
        self.load_schedules()
        
        # Start scheduler thread
        self.scheduler_thread = Thread(target=self._scheduler_loop, daemon=True)
        self.scheduler_thread.start()
        
        logger.info("Detection scheduler started")
    
    def stop(self):
        """Stop the scheduler"""
        if not self.running:
            return
        
        self.running = False
        self.stop_event.set()
        
        if self.scheduler_thread:
            self.scheduler_thread.join(timeout=5.0)
        
        logger.info("Detection scheduler stopped")
    
    def load_schedules(self):
        """Load active schedules from database"""
        try:
            self.schedules = self.db.get_active_schedules()
            logger.info(f"Loaded {len(self.schedules)} active schedules")
        except Exception as e:
            logger.error(f"Failed to load schedules: {e}")
            self.schedules = []
    
    def _scheduler_loop(self):
        """Main scheduler loop"""
        last_run = {}
        
        while self.running and not self.stop_event.is_set():
            try:
                current_time = datetime.now()
                
                for schedule in self.schedules:
                    schedule_id = schedule['id']
                    interval = schedule['interval_seconds']
                    
                    # Check if schedule should run
                    if not self._should_run_schedule(schedule, current_time):
                        continue
                    
                    # Check interval timing
                    last_time = last_run.get(schedule_id)
                    if last_time:
                        elapsed = (current_time - last_time).total_seconds()
                        if elapsed < interval:
                            continue
                    
                    # Run detection
                    logger.debug(f"Running scheduled detection: {schedule['schedule_name']}")
                    self._run_scheduled_detection(schedule)
                    
                    last_run[schedule_id] = current_time
                
                # Sleep for a short interval
                self.stop_event.wait(timeout=1.0)
                
            except Exception as e:
                logger.error(f"Scheduler error: {e}")
                time.sleep(1.0)
    
    def _should_run_schedule(self, schedule: dict, current_time: datetime) -> bool:
        """Check if schedule should run at current time"""
        # Check time window
        start_time = schedule.get('start_time')
        end_time = schedule.get('end_time')
        
        if start_time and end_time:
            current_time_only = current_time.time()
            
            # Parse time strings
            if isinstance(start_time, str):
                start_time = datetime.strptime(start_time, '%H:%M:%S').time()
            if isinstance(end_time, str):
                end_time = datetime.strptime(end_time, '%H:%M:%S').time()
            
            if not (start_time <= current_time_only <= end_time):
                return False
        
        # Check day of week
        days_of_week = schedule.get('days_of_week')
        if days_of_week:
            # Monday is 0, Sunday is 6
            current_day = current_time.weekday()
            if current_day not in days_of_week:
                return False
        
        return True
    
    def _run_scheduled_detection(self, schedule: dict):
        """Run detection for a schedule"""
        try:
            # Check if specific camera is configured
            camera_id = schedule.get('camera_id')
            if camera_id and self.engine.camera.current_camera_config:
                if self.engine.camera.current_camera_config['id'] != camera_id:
                    logger.debug(f"Skipping schedule - wrong camera active")
                    return
            
            # Run detection
            detections = self.engine.detect_frame()
            
            logger.debug(f"Scheduled detection completed: {len(detections)} detections")
            
        except Exception as e:
            logger.error(f"Failed to run scheduled detection: {e}")
    
    def add_simple_schedule(self, interval_seconds: int, schedule_name: str = None):
        """Add a simple interval-based schedule"""
        try:
            if not schedule_name:
                schedule_name = f"Auto detection every {interval_seconds}s"
            
            schedule_id = self.db.add_schedule(
                schedule_name=schedule_name,
                interval_seconds=interval_seconds
            )
            
            self.load_schedules()
            logger.info(f"Added schedule: {schedule_name}")
            
            return schedule_id
            
        except Exception as e:
            logger.error(f"Failed to add schedule: {e}")
            raise
    
    def reload_schedules(self):
        """Reload schedules from database"""
        self.load_schedules()