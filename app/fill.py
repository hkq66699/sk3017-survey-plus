# -*- coding: utf-8 -*-
"""填写端：免登录，通过 /s/<uuid> 直达。

防重复提交策略（工程权衡）：
- 主标识：浏览器 localStorage 中的 UUID（随表单隐藏域提交）；
- 兜底：无 JS 时用 "ip:" + 客户端 IP；
- 数据库 (survey_id, submitter_key) 唯一索引兜底，并发重复提交也拦得住。
- 不单纯按 IP 判重：校园网 NAT 出口 IP 相同，会误伤正常用户。
"""
from flask import (
    Blueprint, redirect, render_template, request, url_for,
)
from sqlalchemy.exc import IntegrityError

from .models import Answer, Option, Question, Submission, Survey, db

bp = Blueprint("fill", __name__)


@bp.route("/s/<suuid>", methods=["GET"])
def fill(suuid):
    survey = Survey.query.filter_by(uuid=suuid).first_or_404()
    if not survey.accept_answer:
        return render_template("fill/closed.html", survey=survey)
    return render_template("fill/fill.html", survey=survey)


@bp.route("/s/<suuid>/submit", methods=["POST"])
def submit(suuid):
    survey = Survey.query.filter_by(uuid=suuid).first_or_404()
    if not survey.accept_answer:
        return render_template("fill/closed.html", survey=survey)

    key = (request.form.get("submitter_key") or "").strip()[:64]
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "")[:45]
    if not key:
        key = "ip:" + ip

    # 先查重，给出友好提示（唯一索引在 commit 时二次兜底）
    exists = Submission.query.filter_by(survey_id=survey.id,
                                        submitter_key=key).first()
    if exists:
        return render_template("fill/duplicate.html", survey=survey)

    # 服务端逐题校验：必填、选项归属、多选至少一项
    collected = []  # (question, option_ids, text)
    for q in survey.questions:
        if q.qtype == "text":
            text = (request.form.get(f"q{q.id}") or "").strip()
            if q.required and not text:
                return _err(survey, f"「{q.title}」为必填项")
            collected.append((q, [], text[:2000]))
        else:
            ids = request.form.getlist(f"q{q.id}")
            try:
                ids = [int(i) for i in ids]
            except ValueError:
                return _err(survey, "提交数据不合法")
            valid_ids = {o.id for o in q.options}
            if any(i not in valid_ids for i in ids):
                return _err(survey, "提交数据不合法：选项不属于该题")
            if q.qtype == "single" and len(ids) > 1:
                return _err(survey, f"「{q.title}」是单选题，只能选一项")
            if q.required and not ids:
                return _err(survey, f"「{q.title}」为必填项")
            collected.append((q, ids, ""))

    submission = Submission(survey_id=survey.id, submitter_key=key, ip=ip)
    db.session.add(submission)
    db.session.flush()
    for q, ids, text in collected:
        if q.qtype == "text":
            if text:
                db.session.add(Answer(
                    submission_id=submission.id, survey_id=survey.id,
                    question_id=q.id, text_answer=text,
                ))
        else:
            for oid in ids:  # 多选：一行一选项
                db.session.add(Answer(
                    submission_id=submission.id, survey_id=survey.id,
                    question_id=q.id, option_id=oid,
                ))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return render_template("fill/duplicate.html", survey=survey)

    return redirect(url_for("fill.thanks", suuid=survey.uuid))


def _err(survey, msg):
    return render_template("fill/fill.html", survey=survey, error=msg), 400


@bp.route("/s/<suuid>/thanks")
def thanks(suuid):
    survey = Survey.query.filter_by(uuid=suuid).first_or_404()
    return render_template("fill/thanks.html", survey=survey)