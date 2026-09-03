"""Decision service implementing business rules for hardware actuation."""
from __future__ import annotations

import logging
from app.models.schemas import (
    DecisionDirection,
    DecisionResult,
    DecisionStatus,
    DetectionResult,
)

logger = logging.getLogger("DECISION")


class DecisionService:
    @staticmethod
    def evaluate(detection: DetectionResult) -> DecisionResult:
        """
        Evaluates a DetectionResult and maps it to a hardware decision.
        
        Rules:
        - target_class == 'can' and detected (>= min_frames) -> ACCEPTED, direction = right
        - target_class == 'glass' and detected (>= min_frames) -> ACCEPTED, direction = left
        - otherwise -> REJECT, class = other, direction = none
        """
        if not detection.detected:
            logger.info(f"[DECISION] REJECT - No target object detected (frames={detection.frames})")
            return DecisionResult(
                status=DecisionStatus.REJECT,
                target_class="other",
                direction=DecisionDirection.NONE,
            )

        target_class = detection.target_class.strip().lower()

        if target_class in ("bubble tea", "can"):
            logger.info(f"[DECISION] ACCEPTED - {target_class} detected with confidence={detection.confidence:.2f}, frames={detection.frames} -> RIGHT (can)")
            return DecisionResult(
                status=DecisionStatus.ACCEPTED,
                target_class="can",
                direction=DecisionDirection.RIGHT,
            )

        if target_class == "glass":
            logger.info(f"[DECISION] ACCEPTED - glass detected with confidence={detection.confidence:.2f}, frames={detection.frames} -> LEFT")
            return DecisionResult(
                status=DecisionStatus.ACCEPTED,
                target_class="glass",
                direction=DecisionDirection.LEFT,
            )

        logger.info(f"[DECISION] REJECT - class '{target_class}' not actionable -> REJECT")
        return DecisionResult(
            status=DecisionStatus.REJECT,
            target_class="other",
            direction=DecisionDirection.NONE,
        )


decision_service = DecisionService()
