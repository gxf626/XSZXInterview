from __future__ import annotations

import threading
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BizError
from app.db.session import SessionLocal
from app.models import InterviewReport, InterviewSession, Resume, SessionAnswer, User
from app.services.model import generate as generate_model
from app.services.model import score as score_model
from app.services.resume_service import get_current_resume


def _now() -> datetime:
    return datetime.now().replace(microsecond=0)


def remaining_seconds(session: InterviewSession) -> int:
    if session.status == "ready":
        return int(session.duration_minutes) * 60
    if not session.deadline_at:
        return 0
    return max(0, int((session.deadline_at - _now()).total_seconds()))


def ensure_not_timeout(db: Session, session: InterviewSession) -> InterviewSession:
    if session.status != "in_progress":
        return session
    if session.deadline_at and _now() >= session.deadline_at:
        return finish_session(db, session, timeout=True)
    return session


def question_view(session: InterviewSession, include_points: bool = False) -> Optional[dict]:
    answers = sorted(session.answers, key=lambda a: a.seq)
    if not answers:
        return None
    idx = min(max(session.current_seq, 1), len(answers)) - 1
    cur = answers[idx]
    data = {
        "uuid": cur.question_uuid,
        "content": cur.question_content,
        "type": cur.question_type,
        "number": cur.seq,
        "total": session.question_count,
        "user_answer": cur.user_answer or "",
        "can_prev": session.current_seq > 1,
    }
    if include_points:
        data["points"] = cur.answer_points
    return data


def create_interview(
    db: Session,
    user: User,
    *,
    exam_mode: str,
    interview_type: str,
    position: str,
    difficulty: int,
    question_count: int,
    duration_minutes: int,
    resume_id: Optional[int],
) -> InterviewSession:
    if exam_mode not in ("practice", "exam"):
        raise BizError(40001, "exam_mode 无效")
    if interview_type not in ("tech", "hr", "mixed"):
        raise BizError(40001, "interview_type 无效")
    if difficulty not in (1, 2, 3):
        raise BizError(40001, "difficulty 无效")
    if not (5 <= question_count <= 20):
        raise BizError(40001, "题量须在 5～20")
    if not (15 <= duration_minutes <= 60):
        raise BizError(40001, "时长须在 15～60 分钟")
    if len(position.strip()) < 2:
        raise BizError(40001, "目标岗位至少 2 个字")

    resume: Optional[Resume] = None
    if resume_id:
        resume = db.get(Resume, resume_id)
        if not resume or resume.user_id != user.id:
            raise BizError(40401, "简历不存在", 404)
    else:
        resume = get_current_resume(db, user)
    if not resume or resume.status != "completed":
        raise BizError(40002, "请先上传并成功解析简历后再开始面试")

    session = InterviewSession(
        user_id=user.id,
        class_id=user.class_id,
        resume_id=resume.id,
        exam_mode=exam_mode,
        interview_type=interview_type,
        position=position.strip(),
        difficulty=difficulty,
        question_count=question_count,
        duration_minutes=duration_minutes,
        input_mode="text",
        status="generating",
        current_seq=1,
        allow_resume=1,
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    # 出题改为后台异步，接口立即返回 generating
    threading.Thread(target=_generate_questions_bg, args=(session.id,), daemon=True).start()
    return session


def _generate_questions_bg(session_id: int) -> None:
    db = SessionLocal()
    try:
        session = db.get(InterviewSession, session_id)
        if not session or session.status != "generating":
            return
        resume = db.get(Resume, session.resume_id)
        if not resume:
            session.status = "generate_failed"
            db.commit()
            return
        try:
            questions = generate_model.generate_questions(
                resume_summary=(resume.parsed_content or {}).get("summary") or resume.parsed_text or "",
                tech_stack=resume.tech_stack or [],
                projects=resume.projects or [],
                position=session.position,
                interview_type=session.interview_type,
                difficulty=session.difficulty,
                question_count=session.question_count,
            )
            now = _now()
            session.questions_generated = questions
            # 出题完成，等待用户点击「开始作答」后再计时
            session.status = "ready"
            session.started_at = None
            session.deadline_at = None
            session.current_seq = 1
            for i, q in enumerate(questions, start=1):
                db.add(
                    SessionAnswer(
                        session_id=session.id,
                        question_uuid=q["uuid"],
                        seq=i,
                        question_content=q["content"],
                        question_type=q["type"],
                        answer_points=q.get("points") or "",
                    )
                )
            db.commit()
        except Exception:  # noqa: BLE001
            session.status = "generate_failed"
            db.commit()
    finally:
        db.close()


def start_answering(db: Session, user: User, session_id: int) -> InterviewSession:
    """用户确认开始作答：进入 in_progress 并启动倒计时。"""
    session = _get_owned_session(db, user, session_id)
    if session.status == "in_progress":
        return session
    if session.status != "ready":
        raise BizError(40002, f"当前状态不可开始作答：{session.status}")
    now = _now()
    session.status = "in_progress"
    session.started_at = now
    session.deadline_at = now + timedelta(minutes=session.duration_minutes)
    db.commit()
    db.refresh(session)
    return session


def assert_can_continue(session: InterviewSession) -> None:
    """考核模式离开后不可续答。"""
    if session.exam_mode == "exam" and session.status == "in_progress" and not session.allow_resume:
        raise BizError(40002, "考核模式不允许中途退出后续答，本场已结束作答")


def leave_exam_session(db: Session, user: User, session_id: int) -> InterviewSession:
    """学员离开考核答题页：禁止续答并自动交卷。"""
    session = _get_owned_session(db, user, session_id)
    if session.exam_mode != "exam":
        return session
    if session.status != "in_progress":
        return session
    session.allow_resume = 0
    db.commit()
    return finish_session(db, session, timeout=False)


def rescore_session(db: Session, user: User, session_id: int) -> dict:
    """评分失败后重新触发后台评分。"""
    session = _get_owned_session(db, user, session_id)
    if session.status not in ("scoring", "completed", "timeout"):
        raise BizError(40002, "当前场次状态不可重评")
    report = db.scalar(select(InterviewReport).where(InterviewReport.session_id == session_id))
    if not report:
        raise BizError(40401, "报告不存在", 404)
    if report.status != "failed":
        raise BizError(40002, "仅评分失败时可重试")
    report.status = "scoring"
    report.summary = None
    report.suggestions = None
    # 保留 teacher_comment；timeout 场次保持 timeout
    if session.status != "timeout":
        session.status = "scoring"
    db.commit()
    threading.Thread(target=_score_session_bg, args=(session.id,), daemon=True).start()
    return {"session_id": session.id, "status": "scoring"}


def submit_answer(db: Session, user: User, session_id: int, question_uuid: str, answer: str) -> dict:
    session = _get_owned_session(db, user, session_id)
    session = ensure_not_timeout(db, session)
    assert_can_continue(session)
    if session.status != "in_progress":
        raise BizError(40002, f"当前场次状态不可作答：{session.status}")

    answers = {a.question_uuid: a for a in session.answers}
    cur = answers.get(question_uuid)
    if not cur:
        raise BizError(40401, "题目不存在", 404)
    if cur.seq != session.current_seq:
        raise BizError(40002, "请先定位到要作答的题目")

    cur.user_answer = answer
    cur.answered_at = _now()

    if session.current_seq >= session.question_count:
        db.commit()
        session = finish_session(db, session, timeout=False)
        return {"finished": True, "status": session.status, "remaining_seconds": 0}

    session.current_seq += 1
    db.commit()
    db.refresh(session)
    return {
        "finished": False,
        "status": session.status,
        "remaining_seconds": remaining_seconds(session),
        "current": question_view(session),
    }


def prev_question(
    db: Session,
    user: User,
    session_id: int,
    question_uuid: str,
    answer: str = "",
) -> dict:
    """返回上一题；先保存当前题草稿，便于来回修改。"""
    session = _get_owned_session(db, user, session_id)
    session = ensure_not_timeout(db, session)
    assert_can_continue(session)
    if session.status != "in_progress":
        raise BizError(40002, f"当前场次状态不可作答：{session.status}")
    if session.current_seq <= 1:
        raise BizError(40002, "已是第一题，无法返回上一题")

    answers = {a.question_uuid: a for a in session.answers}
    cur = answers.get(question_uuid)
    if not cur:
        raise BizError(40401, "题目不存在", 404)
    if cur.seq != session.current_seq:
        raise BizError(40002, "请先定位到当前题目再返回")

    cur.user_answer = answer
    cur.answered_at = _now()
    session.current_seq -= 1
    db.commit()
    db.refresh(session)
    return {
        "finished": False,
        "status": session.status,
        "remaining_seconds": remaining_seconds(session),
        "current": question_view(session),
    }


def finish_session(db: Session, session: InterviewSession, timeout: bool = False) -> InterviewSession:
    if session.status in ("scoring", "completed", "timeout"):
        return session
    session.finished_at = _now()
    # 超时场次状态记为 timeout；正常交卷为 scoring。二者均启动后台评分。
    session.status = "timeout" if timeout else "scoring"
    db.commit()

    report = db.scalar(select(InterviewReport).where(InterviewReport.session_id == session.id))
    if not report:
        report = InterviewReport(session_id=session.id, status="scoring")
        db.add(report)
    else:
        report.status = "scoring"
    db.commit()

    threading.Thread(target=_score_session_bg, args=(session.id,), daemon=True).start()
    db.refresh(session)
    return session


def finish_by_user(db: Session, user: User, session_id: int) -> InterviewSession:
    session = _get_owned_session(db, user, session_id)
    session = ensure_not_timeout(db, session)
    if session.status not in ("in_progress",):
        if session.status in ("scoring", "completed", "timeout"):
            return session
        raise BizError(40002, f"当前状态不可交卷：{session.status}")
    return finish_session(db, session, timeout=False)


def _score_session_bg(session_id: int) -> None:
    db = SessionLocal()
    try:
        session = db.get(InterviewSession, session_id)
        if not session:
            return
        resume = db.get(Resume, session.resume_id)
        report = db.scalar(select(InterviewReport).where(InterviewReport.session_id == session_id))
        if not report:
            report = InterviewReport(session_id=session_id, status="scoring")
            db.add(report)
            db.commit()
            db.refresh(report)

        resume_summary = ""
        tech_stack = []
        if resume:
            resume_summary = (resume.parsed_content or {}).get("summary") or resume.parsed_text or ""
            tech_stack = resume.tech_stack or []

        dim_acc: dict[str, list[float]] = {}
        briefs = []
        scores: list[float] = []
        for ans in sorted(session.answers, key=lambda a: a.seq):
            try:
                result = score_model.score_answer(
                    resume_summary=resume_summary,
                    tech_stack=tech_stack,
                    position=session.position,
                    question=ans.question_content,
                    points=ans.answer_points or "",
                    answer=ans.user_answer or "",
                    question_type=ans.question_type,
                )
                ans.score = Decimal(str(round(result["score"], 2)))
                feedback = result.get("comment") or ""
                if result.get("suggestion"):
                    feedback = f"{feedback}\n建议：{result['suggestion']}".strip()
                ans.feedback = feedback
                scores.append(float(ans.score))
                for k, v in (result.get("dimensions") or {}).items():
                    try:
                        dim_acc.setdefault(str(k), []).append(float(v))
                    except (TypeError, ValueError):
                        pass
                briefs.append(
                    {
                        "seq": ans.seq,
                        "type": ans.question_type,
                        "score": float(ans.score),
                        "feedback": ans.feedback,
                    }
                )
            except Exception as exc:  # noqa: BLE001
                ans.feedback = f"单题评分失败：{exc}"
                ans.score = Decimal("0")
                briefs.append({"seq": ans.seq, "type": ans.question_type, "score": 0, "feedback": ans.feedback})
            db.commit()

        total = round(sum(scores) / len(scores), 2) if scores else 0.0
        dimensions = {k: round(sum(vs) / len(vs), 2) for k, vs in dim_acc.items() if vs}
        try:
            summary_data = score_model.summarize_report(
                resume_summary=resume_summary,
                position=session.position,
                total_score=total,
                answer_briefs=briefs,
            )
        except Exception:  # noqa: BLE001
            summary_data = {"summary": "本场面试已完成。", "suggestions": "请结合逐题点评继续准备。"}

        report.total_score = Decimal(str(total))
        report.dimension_scores = dimensions
        report.summary = summary_data.get("summary")
        report.suggestions = summary_data.get("suggestions")
        report.status = "completed"
        # 场次状态：timeout 保持 timeout，否则 completed
        if session.status != "timeout":
            session.status = "completed"
        db.commit()
    except Exception as exc:  # noqa: BLE001
        try:
            report = db.scalar(select(InterviewReport).where(InterviewReport.session_id == session_id))
            if report:
                report.status = "failed"
                report.summary = f"评分失败：{exc}"
                db.commit()
        except Exception:  # noqa: BLE001
            db.rollback()
    finally:
        db.close()


def _get_owned_session(db: Session, user: User, session_id: int) -> InterviewSession:
    session = db.get(InterviewSession, session_id)
    if not session:
        raise BizError(40401, "面试场次不存在", 404)
    if user.role == "student" and session.user_id != user.id:
        raise BizError(40301, "无权限", 403)
    if user.role == "teacher":
        student = db.get(User, session.user_id)
        if not student or not student.class_id:
            raise BizError(40301, "无权限", 403)
        from app.models import Class

        clazz = db.get(Class, student.class_id)
        if not clazz or clazz.teacher_id != user.id:
            raise BizError(40301, "无权限", 403)
    return session


def get_report(db: Session, user: User, session_id: int) -> dict:
    session = _get_owned_session(db, user, session_id)
    session = ensure_not_timeout(db, session)
    report = db.scalar(select(InterviewReport).where(InterviewReport.session_id == session_id))
    answers = []
    for a in sorted(session.answers, key=lambda x: x.seq):
        item = {
            "seq": a.seq,
            "question_content": a.question_content,
            "question_type": a.question_type,
            "user_answer": a.user_answer,
            "score": float(a.score) if a.score is not None else None,
            "feedback": a.feedback,
        }
        # 报告中展示要点
        if report and report.status == "completed":
            item["answer_points"] = a.answer_points
        answers.append(item)
    return {
        "session_id": session.id,
        "session_status": session.status,
        "exam_mode": session.exam_mode,
        "interview_type": session.interview_type,
        "position": session.position,
        "status": report.status if report else "scoring",
        "total_score": float(report.total_score) if report and report.total_score is not None else None,
        "dimension_scores": report.dimension_scores if report else None,
        "summary": report.summary if report else None,
        "suggestions": report.suggestions if report else None,
        "teacher_comment": report.teacher_comment if report else None,
        "answers": answers,
        "report_id": report.id if report else None,
        "allow_resume": bool(getattr(session, "allow_resume", 1)),
        "can_rescore": bool(report and report.status == "failed"),
    }


def get_student_interview_analytics(db: Session, user: User, *, limit: int = 10) -> dict:
    """学员个人资料页：成绩趋势、能力雷达、岗位拆分、题型差距、完成纪律。"""
    limit = max(3, min(int(limit or 10), 20))
    empty = {
        "summary": {
            "total_sessions": 0,
            "scored_sessions": 0,
            "avg_score": None,
            "best_score": None,
            "latest_score": None,
        },
        "score_trend": [],
        "knowledge_radar": {},
        "type_scores": {"tech": None, "hr": None, "gap": None, "stronger": None, "hint": ""},
        "completion": {
            "started": 0,
            "normal_completed": 0,
            "timeout": 0,
            "early_exit": 0,
            "unfinished": 0,
            "completion_rate": None,
            "timeout_rate": None,
            "early_exit_rate": None,
        },
    }
    sessions = db.scalars(
        select(InterviewSession)
        .where(InterviewSession.user_id == user.id)
        .order_by(InterviewSession.id.desc())
        .limit(50)
    ).all()
    if not sessions:
        return empty

    session_ids = [s.id for s in sessions]
    reports = db.scalars(
        select(InterviewReport).where(
            InterviewReport.session_id.in_(session_ids),
            InterviewReport.status == "completed",
        )
    ).all()
    report_map = {r.session_id: r for r in reports}

    # —— 完成率 / 超时 / 中途退出（考核离开）——
    # 进入过作答：已开始计时，或已进入作答后状态
    started_sessions = [
        s
        for s in sessions
        if s.started_at is not None
        or s.status in ("in_progress", "scoring", "completed", "timeout")
    ]
    started_n = len(started_sessions)
    timeout_n = 0
    early_exit_n = 0
    normal_completed_n = 0
    unfinished_n = 0
    for s in started_sessions:
        is_early = s.exam_mode == "exam" and int(getattr(s, "allow_resume", 1) or 0) == 0
        if s.status == "timeout":
            timeout_n += 1
        elif is_early:
            # 考核中途离开后会自动交卷并评分，与超时、正常完成互斥
            early_exit_n += 1
        elif s.status == "completed":
            normal_completed_n += 1
        else:
            # in_progress / scoring 等尚未出最终结果
            unfinished_n += 1

    settled_n = normal_completed_n + timeout_n + early_exit_n
    rate_base = settled_n or started_n
    completion = {
        "started": started_n,
        "normal_completed": normal_completed_n,
        "timeout": timeout_n,
        "early_exit": early_exit_n,
        "unfinished": unfinished_n,
        "completion_rate": round(normal_completed_n * 100.0 / rate_base, 1) if rate_base else None,
        "timeout_rate": round(timeout_n * 100.0 / rate_base, 1) if rate_base else None,
        "early_exit_rate": round(early_exit_n * 100.0 / rate_base, 1) if rate_base else None,
    }

    # 已评分场次：按实际结束时间（非 session id）取最近 limit，再按时间正序画折线
    # 说明：旧场次可能很晚才 timeout/交卷，id 更大但 finished_at 更早，按 id 排序会把 08-15 挤到左侧
    def _session_when(s: InterviewSession):
        return s.finished_at or s.started_at or s.created_at

    scored_rows: list[tuple[InterviewSession, InterviewReport]] = []
    for s in sessions:
        r = report_map.get(s.id)
        if r and r.total_score is not None:
            scored_rows.append((s, r))
    scored_rows.sort(
        key=lambda pair: (_session_when(pair[0]) is not None, _session_when(pair[0]), pair[0].id),
        reverse=True,
    )
    # 全部已评分（窗口内）用于汇总；趋势只取最近 limit（按结束时间）
    all_scored = list(scored_rows)
    scored_rows = scored_rows[:limit]
    scored_rows.reverse()

    score_trend = []
    for s, r in scored_rows:
        finished = _session_when(s)
        score_trend.append(
            {
                "session_id": s.id,
                "position": s.position,
                "interview_type": s.interview_type,
                "exam_mode": s.exam_mode,
                "total_score": float(r.total_score) if r.total_score is not None else None,
                "finished_at": finished.isoformat(sep=" ", timespec="minutes") if finished else None,
                "label": (finished.strftime("%m-%d") if finished else f"#{s.id}"),
            }
        )

    # 维度雷达：多场 dimension_scores 均值（趋势窗口）
    dim_acc: dict[str, list[float]] = {}
    for _, r in scored_rows:
        dims = r.dimension_scores or {}
        if not isinstance(dims, dict):
            continue
        for k, v in dims.items():
            try:
                val = float(v)
            except (TypeError, ValueError):
                continue
            dim_acc.setdefault(str(k), []).append(max(0.0, min(100.0, val)))

    preferred = ["技术深度", "岗位匹配度", "表达清晰度", "逻辑性", "针对性"]
    knowledge_radar: dict[str, float] = {}
    for name in preferred:
        if name in dim_acc and dim_acc[name]:
            knowledge_radar[name] = round(sum(dim_acc[name]) / len(dim_acc[name]), 1)
    for name, vals in dim_acc.items():
        if name not in knowledge_radar and vals:
            knowledge_radar[name] = round(sum(vals) / len(vals), 1)

    # 技术题 / 人事题差距（趋势窗口内答题）
    type_acc: dict[str, list[float]] = {"tech": [], "hr": []}
    if scored_rows:
        scored_ids = [s.id for s, _ in scored_rows]
        answers = db.scalars(
            select(SessionAnswer).where(SessionAnswer.session_id.in_(scored_ids))
        ).all()
        for a in answers:
            if a.score is None:
                continue
            qtype = (a.question_type or "").lower()
            if qtype in type_acc:
                type_acc[qtype].append(float(a.score))

    tech_avg = round(sum(type_acc["tech"]) / len(type_acc["tech"]), 1) if type_acc["tech"] else None
    hr_avg = round(sum(type_acc["hr"]) / len(type_acc["hr"]), 1) if type_acc["hr"] else None
    gap = None
    stronger = None
    hint = "暂无足够的技术题/人事题得分用于对比"
    if tech_avg is not None and hr_avg is not None:
        gap = round(abs(tech_avg - hr_avg), 1)
        peak = max(tech_avg, hr_avg, 0.01)
        # 以相对分差为主：低分时 4.3 vs 1.6（相对约 63%）应判偏科，不能只看绝对分差
        relative = gap / peak
        if relative < 0.2 or gap < 1.5:
            stronger = "balanced"
            hint = "技术题与人事题表现接近，发展较均衡"
        elif tech_avg > hr_avg:
            stronger = "tech"
            hint = f"技术题明显更强（高 {gap} 分），可加强沟通协作与职业表达类练习"
        else:
            stronger = "hr"
            hint = f"人事题明显更强（高 {gap} 分），可加强技术原理与项目深挖类练习"
    elif tech_avg is not None:
        hint = "近期主要是技术题，人事题样本不足"
    elif hr_avg is not None:
        hint = "近期主要是人事题，技术题样本不足"

    type_scores = {
        "tech": tech_avg,
        "hr": hr_avg,
        "tech_count": len(type_acc["tech"]),
        "hr_count": len(type_acc["hr"]),
        "gap": gap,
        "stronger": stronger,
        "hint": hint,
    }

    if len(knowledge_radar) < 3:
        if tech_avg is not None:
            knowledge_radar.setdefault("技术题掌握", tech_avg)
        if hr_avg is not None:
            knowledge_radar.setdefault("人事题表现", hr_avg)
        scores_only = [float(r.total_score) for _, r in scored_rows if r.total_score is not None]
        if scores_only and "综合表现" not in knowledge_radar:
            knowledge_radar["综合表现"] = round(sum(scores_only) / len(scores_only), 1)

    all_scores = [float(r.total_score) for _, r in all_scored if r.total_score is not None]
    return {
        "summary": {
            "total_sessions": len(sessions),
            "scored_sessions": len(all_scored),
            "avg_score": round(sum(all_scores) / len(all_scores), 1) if all_scores else None,
            "best_score": round(max(all_scores), 1) if all_scores else None,
            "latest_score": round(all_scores[0], 1) if all_scores else None,
        },
        "score_trend": score_trend,
        "knowledge_radar": knowledge_radar,
        "type_scores": type_scores,
        "completion": completion,
    }
