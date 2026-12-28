import time
from datetime import datetime, timezone
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, OperationalError
from backend.app.models import LearningEvent, EventType
from backend.app.models import TopicPerformance


class EventRecorderService:
    """
    Handles recording of atomic longitudinal LearningEvents and maintains
    the aggregated TopicPerformance evidence layer.
    """

    @staticmethod
    def record_event(
        db: Session,
        student_id: str,
        topic_id: str,
        event_type: EventType,
        timestamp: Optional[datetime] = None,
        session_id: Optional[str] = None,
        attempt_id: Optional[str] = None,
        score: Optional[float] = None,
        correctness: Optional[bool] = None,
        response_time_ms: Optional[int] = None,
        hint_used: Optional[bool] = None,
        attempt_number: int = 1,
        event_metadata: Optional[Dict[str, Any]] = None,
        idempotency_key: Optional[str] = None,
        auto_commit: bool = False
    ) -> LearningEvent:
        if timestamp is None:
            timestamp = datetime.now(timezone.utc)

        # Validation safeguards
        if score is not None and score < 0:
            raise ValueError(f"Event score cannot be negative, got {score}")
        if response_time_ms is not None and response_time_ms < 0:
            raise ValueError(f"Event response_time_ms cannot be negative, got {response_time_ms}")
        if attempt_number is not None and attempt_number < 1:
            raise ValueError(f"Event attempt_number must be >= 1, got {attempt_number}")

        # Semantic normalization by event_type
        if event_type == EventType.LEARN:
            correctness = None
            score = None
        elif event_type == EventType.REVIEW:
            correctness = None

        from backend.app.services.topic_resolver import get_or_create_student_profile

        student = get_or_create_student_profile(db, student_id)
        effective_student_id = student.id if student else student_id

        meta = dict(event_metadata) if event_metadata else {}
        if idempotency_key:
            meta["idempotency_key"] = idempotency_key
        if hint_used is None:
            meta.setdefault("hint_telemetry_available", False)
        else:
            meta.setdefault("hint_telemetry_available", True)

        effective_idempotency_key = meta.get("idempotency_key")

        max_retries = 5 if auto_commit else 1
        for attempt_i in range(max_retries):
            try:
                if effective_idempotency_key:
                    # 1a. Fast indexed lookup on durable unique column
                    existing_col = (
                        db.query(LearningEvent)
                        .filter(LearningEvent.idempotency_key == effective_idempotency_key)
                        .first()
                    )
                    if existing_col is not None:
                        return existing_col

                    # 1b. Legacy metadata fallback for pre-EI-6S rows with idempotency_key=NULL
                    legacy_rows = (
                        db.query(LearningEvent)
                        .filter(
                            LearningEvent.student_id == effective_student_id,
                            LearningEvent.topic_id == topic_id,
                            LearningEvent.event_type == event_type,
                            LearningEvent.idempotency_key.is_(None),
                        )
                        .all()
                    )
                    for ev in legacy_rows:
                        if ev.event_metadata and ev.event_metadata.get("idempotency_key") == effective_idempotency_key:
                            return ev

                # 1. Insert immutable raw learning event FIRST inside SAVEPOINT so a unique-constraint
                #    race rolls back ONLY this insert (never mutating TopicPerformance/InterventionExposure
                #    or poisoning an outer auto_commit=False transaction).
                event = LearningEvent(
                    student_id=effective_student_id,
                    topic_id=topic_id,
                    event_type=event_type,
                    timestamp=timestamp,
                    session_id=session_id,
                    attempt_id=attempt_id,
                    score=score,
                    correctness=correctness,
                    response_time_ms=response_time_ms,
                    hint_used=bool(hint_used) if hint_used is not None else False,
                    attempt_number=attempt_number,
                    idempotency_key=effective_idempotency_key,
                    event_metadata=meta if meta else None,
                )
                # On SQLite (pysqlite default isolation), ensure an explicit outer BEGIN
                # exists before opening a SAVEPOINT; otherwise RELEASE SAVEPOINT auto-commits
                # even when auto_commit=False, breaking caller rollback safety.
                bind = db.get_bind()
                if bind is not None and bind.dialect.name == "sqlite":
                    conn = db.connection()
                    fairy = conn.connection
                    raw_conn = getattr(fairy, "driver_connection", None) or fairy
                    if hasattr(raw_conn, "in_transaction") and not raw_conn.in_transaction:
                        conn.exec_driver_sql("BEGIN")
                try:
                    with db.begin_nested():
                        db.add(event)
                        db.flush()
                except IntegrityError:
                    if effective_idempotency_key:
                        winner = (
                            db.query(LearningEvent)
                            .filter(LearningEvent.idempotency_key == effective_idempotency_key)
                            .first()
                        )
                        if winner is not None:
                            return winner
                    raise

                # 2. Update TopicPerformance evidence aggregation (ONLY reached by winning insert)
                EventRecorderService._update_topic_performance(
                    db=db,
                    student_id=effective_student_id,
                    topic_id=topic_id,
                    event_type=event_type,
                    timestamp=timestamp,
                    correctness=correctness,
                    response_time_ms=response_time_ms,
                    hint_used=bool(hint_used) if hint_used is not None else False,
                )

                # 3. Auto-record InterventionExposure for active longitudinal cycle (idempotent)
                if "longitudinal_cycle_id" not in meta:
                    db.flush()
                    EventRecorderService._record_active_cycle_intervention(
                        db=db,
                        event=event,
                        student_id=effective_student_id,
                        topic_id=topic_id,
                        event_type=event_type,
                        timestamp=timestamp,
                        hint_used=bool(hint_used) if hint_used is not None else False,
                    )

                if auto_commit:
                    db.commit()
                    db.refresh(event)

                return event
            except (IntegrityError, OperationalError) as exc:
                if auto_commit:
                    db.rollback()
                    if attempt_i == max_retries - 1:
                        raise exc
                    time.sleep(0.04 * (attempt_i + 1))
                else:
                    raise exc


    @staticmethod
    def _update_topic_performance(
        db: Session,
        student_id: str,
        topic_id: str,
        event_type: EventType,
        timestamp: datetime,
        correctness: Optional[bool],
        response_time_ms: Optional[int],
        hint_used: bool,
    ) -> TopicPerformance:
        perf = (
            db.query(TopicPerformance)
            .filter(
                TopicPerformance.student_id == student_id,
                TopicPerformance.topic_id == topic_id
            )
            .first()
        )

        if not perf:
            for obj in db.new:
                if (
                    isinstance(obj, TopicPerformance)
                    and obj.student_id == student_id
                    and obj.topic_id == topic_id
                ):
                    perf = obj
                    break

        if not perf:
            perf = TopicPerformance(
                student_id=student_id,
                topic_id=topic_id,
                total_attempts=0,
                correct_attempts=0,
                accuracy=0.0,
                practice_count=0,
                revision_count=0,
                average_response_time=0.0,
                hint_usage_count=0,
                mastery_state="UNASSESSED",
            )
            db.add(perf)

        perf.last_activity_at = timestamp

        if hint_used:
            perf.hint_usage_count += 1

        if event_type == EventType.PRACTICE:
            perf.practice_count += 1
        elif event_type == EventType.REVISION:
            perf.revision_count += 1

        # If question/assessment attempt occurred
        if correctness is not None:
            prev_total = perf.total_attempts
            perf.total_attempts += 1
            if correctness:
                perf.correct_attempts += 1
                perf.last_success_at = timestamp

            perf.accuracy = round((perf.correct_attempts / perf.total_attempts) * 100.0, 2)

            if response_time_ms is not None:
                current_avg = perf.average_response_time or 0.0
                perf.average_response_time = round(
                    ((current_avg * prev_total) + response_time_ms) / perf.total_attempts, 2
                )

            # Update evidence-based mastery state
            if perf.total_attempts >= 5 and perf.accuracy >= 80.0:
                perf.mastery_state = "MASTERED"
            elif perf.total_attempts >= 3 and perf.accuracy >= 50.0:
                perf.mastery_state = "PRACTICING"
            elif perf.total_attempts >= 1:
                perf.mastery_state = "NOVICE"

        return perf

    @staticmethod
    def _record_active_cycle_intervention(
        db: Session,
        *,
        event: LearningEvent,
        student_id: str,
        topic_id: str,
        event_type: EventType,
        timestamp: datetime,
        hint_used: bool,
    ) -> None:
        """Link an atomic LearningEvent to any active LongitudinalCycle via InterventionExposure."""
        from backend.app.domain.longitudinal.state_machine import InterventionType, ensure_utc
        from backend.app.models.longitudinal_models import InterventionExposure, LongitudinalCycle

        active_cycle = (
            db.query(LongitudinalCycle)
            .filter(LongitudinalCycle.active_lock_key == f"{student_id}:{topic_id}")
            .first()
        )
        if not active_cycle:
            return

        if event_type == EventType.PRACTICE:
            itype = (
                InterventionType.GUIDED_PRACTICE.value
                if (hint_used or active_cycle.current_round == 2)
                else InterventionType.INDEPENDENT_PRACTICE.value
            )
        elif event_type == EventType.REVISION:
            itype = InterventionType.REVISION_ACTIVITY.value
        elif event_type == EventType.LEARN:
            itype = InterventionType.EXPLANATION_EXPOSURE.value
        elif event_type == EventType.REVIEW:
            itype = InterventionType.ASSESSMENT_FEEDBACK.value
        else:
            itype = InterventionType.INDEPENDENT_PRACTICE.value

        dedup_key = f"{active_cycle.id}:{itype}:event_recorder:{event.id}"[:160]
        exists = db.query(InterventionExposure).filter(InterventionExposure.dedup_key == dedup_key).first()
        if exists:
            return

        db.add(
            InterventionExposure(
                cycle_id=active_cycle.id,
                student_id=student_id,
                topic_id=topic_id,
                intervention_type=itype,
                occurred_at=ensure_utc(timestamp),
                learning_event_id=event.id,
                source_system="event_recorder",
                source_reference_id=event.id,
                dedup_key=dedup_key,
                exposure_details_json={"event_type": event_type.value, "hint_used": hint_used},
            )
        )
        db.flush()
