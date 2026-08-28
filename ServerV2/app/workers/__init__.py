"""Workers package."""
from app.workers.detection_worker import detection_worker_main
from app.workers.annotation_worker import annotation_worker_main

__all__ = ["detection_worker_main", "annotation_worker_main"]
