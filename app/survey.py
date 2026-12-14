# -*- coding: utf-8 -*-
"""问卷管理模块（创建者）：列表 / 创建 / 编辑 / 关闭 / 删除 / 模板。

规则：
- 截止前可编辑；已有提交后锁定题目结构，只允许改标题/说明/截止时间，
  避免统计口径被破坏（工程权衡，详见 docs/设计文档.md）。
- 所有写接口校验登录态与归属权，防止越权操作他人问卷。
"""
import uuid as uuidlib
from datetime import datetime

from flask import (
    Blueprint, abort, g, jsonify, render_template, request, url_for,
)
from sqlalchemy import func

from .models import Answer, Option, Question, Submission, Survey, db
from .utils import login_required

bp = Blueprint("survey", __name__)

# 问卷模板（加分功能）：一键生成常见问卷结构
TEMPLATES = {
    "signup": {
        "title": "活动报名",
        "description": "请填写以下信息完成报名",
        "questions": [
            {"qtype": "text", "title": "你的姓名", "required": True, "options": []},
            {"qtype": "text", "title": "联系方式（手机/微信）", "required": True, "options": []},
            {"qtype": "single", "title": "你想参加的场次", "required": True,
             "options": ["上午场", "下午场", "晚场"]},
            {"qtype": "multiple", "title": "你感兴趣的环节（可多选）", "required": False,
             "options": ["主题分享", "互动游戏", "自由交流", "抽奖"]},
        ],
    },
    "satisfaction": {
        "title": "活动满意度调查",
        "description": "感谢参与，你的反馈能帮我们把下次活动做得更好",
        "questions": [
            {"qtype": "single", "title": "你对本次活动的总体满意度", "required": True,
             "options": ["非常满意", "满意", "一般", "不满意"]},
            {"qtype": "multiple", "title": "你觉得做得好的方面（可多选）", "required": True,
             "options": ["内容质量", "组织安排", "现场氛围", "后勤保障"]},
            {"qtype": "text", "title": "其他建议或想说的话", "required": False, "options": []},
        ],
    },
}


def _own_survey_or_404(survey_id: int) -> Survey:
    survey = Survey.query.get_or_404(survey_id)
    if survey.creator_id != g.user.id:
        abort(403)
    return survey


def _validate_payload(data):
    """校验前端提交的问卷 JSON，返回 (错误信息, 规范化数据)。"""
    title = (data.get("title") or "").strip()
    if not title or len(title) > 200:
        return "问卷标题不能为空且不超过 200 字", None
    description = (data.get("description") or "").strip()

    deadline = None
    raw_deadline = (data.get("deadline") or "").strip()
    if raw_deadline:
        try:
            deadline = datetime.fromisoformat(raw_deadline)
        except ValueError:
            return "截止时间格式不正确", None
        if deadline <= datetime.now():
            return "截止时间必须晚于当前时间", None

    questions = data.get("questions") or []
    if not 1 <= len(questions) <= 50:
        return "问卷需包含 1~50 道题目", None

    norm_questions = []
    for i, q in enumerate(questions, 1):
        qtype = q.get("qtype")
        qtitle = (q.get("title") or "").strip()
        if qtype not in ("single", "multiple", "text"):
            return f"第 {i} 题题型不合法", None
        if not qtitle or len(qtitle) > 300:
            return f"第 {i} 题题干不能为空且不超过 300 字", None
        options = []
        if qtype in ("single", "multiple"):
            options = [str(o).strip() for o in (q.get("options") or []) if str(o).strip()]
            if not 2 <= len(options) <= 20:
                return f"第 {i} 题（选择题）需要 2~20 个非空选项", None
            if any(len(o) > 200 for o in options):
                return f"第 {i} 题选项内容过长（上限 200 字）", None
        norm_questions.append({
            "qtype": qtype, "title": qtitle,
            "required": bool(q.get("required", True)), "options": options,
        })

    return None, {
        "title": title, "description": description,
        "deadline": deadline, "questions": norm_questions,
    }


@bp.route("/")
@login_required
def dashboard():
    rows = (
        db.session.query(Survey, func.count(func.distinct(Submission.id)))
        .outerjoin(Submission, Submission.survey_id == Survey.id)
        .filter(Survey.creator_id == g.user.id)
        .group_by(Survey.id)
        .order_by(Survey.created_at.desc())
        .all()
    )
    return render_template("survey/dashboard.html", rows=rows)


@bp.route("/survey/new")
@login_required
def new():
    tpl_key = request.args.get("template", "")
    tpl = TEMPLATES.get(tpl_key)
    init = {"id": None, **(tpl or {"title": "", "description": "", "questions": []}),
            "deadline": ""}
    return render_template("survey/builder.html", mode="new",
                           init_json=init, templates=TEMPLATES.keys())


@bp.route("/survey/<int:survey_id>/edit")
@login_required
def edit(survey_id):
    survey = _own_survey_or_404(survey_id)
    if survey.is_expired:
        return render_template("error.html", code=400,
                               msg="问卷已过截止时间，不能再编辑"), 400
    locked = Submission.query.filter_by(survey_id=survey.id).count() > 0
    init = {
        "id": survey.id,
        "title": survey.title,
        "description": survey.description or "",
        "deadline": survey.deadline.strftime("%Y-%m-%dT%H:%M") if survey.deadline else "",
        "questions": [
            {"qtype": q.qtype, "title": q.title, "required": q.required,
             "options": [o.content for o in q.options]}
            for q in survey.questions
        ],
    }
    return render_template("survey/builder.html", mode="edit",
                           init_json=init, locked=locked, survey=survey,
                           templates=TEMPLATES.keys())


@bp.route("/survey/save", methods=["POST"])
@login_required
def save():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(ok=False, msg="请求数据格式错误"), 400

    error, norm = _validate_payload(data)
    if error:
        return jsonify(ok=False, msg=error), 400

    survey_id = data.get("id")
    if survey_id:  # 编辑
        survey = Survey.query.get(survey_id)
        if survey is None:
            return jsonify(ok=False, msg="问卷不存在"), 404
        if survey.creator_id != g.user.id:
            return jsonify(ok=False, msg="无权操作他人问卷"), 403
        if survey.is_expired:
            return jsonify(ok=False, msg="问卷已过截止时间，不能再编辑"), 400
        survey.title = norm["title"]
        survey.description = norm["description"]
        survey.deadline = norm["deadline"]
        has_answers = Submission.query.filter_by(survey_id=survey.id).count() > 0
        if not has_answers:
            # 无提交时才允许重建题目结构
            Question.query.filter_by(survey_id=survey.id).delete()
            _build_questions(survey, norm["questions"])
    else:  # 新建
        survey = Survey(
            uuid=str(uuidlib.uuid4()), title=norm["title"],
            description=norm["description"], deadline=norm["deadline"],
            creator_id=g.user.id,
        )
        db.session.add(survey)
        db.session.flush()
        _build_questions(survey, norm["questions"])

    db.session.commit()
    return jsonify(ok=True, id=survey.id,
                   fill_url=url_for("fill.fill", suuid=survey.uuid, _external=True))


def _build_questions(survey, questions):
    for qi, q in enumerate(questions):
        question = Question(
            survey_id=survey.id, qtype=q["qtype"], title=q["title"],
            required=q["required"], sort_order=qi,
        )
        db.session.add(question)
        db.session.flush()
        for oi, content in enumerate(q["options"]):
            db.session.add(Option(question_id=question.id, content=content,
                                  sort_order=oi))


@bp.route("/survey/<int:survey_id>/toggle", methods=["POST"])
@login_required
def toggle(survey_id):
    survey = _own_survey_or_404(survey_id)
    survey.status = "closed" if survey.status == "open" else "open"
    db.session.commit()
    return jsonify(ok=True, status=survey.status)


@bp.route("/survey/<int:survey_id>/delete", methods=["POST"])
@login_required
def delete(survey_id):
    survey = _own_survey_or_404(survey_id)
    # 先删答案再删提交/题目，避免外键约束报错（MySQL 下无级联时尤其重要）
    Answer.query.filter_by(survey_id=survey.id).delete()
    Submission.query.filter_by(survey_id=survey.id).delete()
    for q in survey.questions:
        Option.query.filter_by(question_id=q.id).delete()
    Question.query.filter_by(survey_id=survey.id).delete()
    db.session.delete(survey)
    db.session.commit()
    return jsonify(ok=True)