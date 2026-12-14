# -*- coding: utf-8 -*-
"""统计端：实时聚合 + ECharts 数据接口 + CSV 导出。

- 聚合全部在服务端用 SQL（GROUP BY + COUNT）完成，前端只负责渲染；
- 选择题用 LEFT JOIN 保证 0 票选项也出现在图表里；
- CSV 带 UTF-8 BOM，Excel 直接打开不乱码。
"""
import csv
import io

from flask import Blueprint, Response, g, jsonify, render_template
from sqlalchemy import func

from .models import Answer, Option, Submission, Survey, db
from .utils import login_required

bp = Blueprint("stats", __name__)


def _own_survey(survey_id):
    survey = Survey.query.get_or_404(survey_id)
    if survey.creator_id != g.user.id:
        from flask import abort
        abort(403)
    return survey


@bp.route("/survey/<int:survey_id>/stats")
@login_required
def stats_page(survey_id):
    survey = _own_survey(survey_id)
    return render_template("stats/stats.html", survey=survey)


@bp.route("/survey/<int:survey_id>/stats/data")
@login_required
def stats_data(survey_id):
    survey = _own_survey(survey_id)
    total = Submission.query.filter_by(survey_id=survey.id).count()

    questions = []
    for q in survey.questions:
        item = {"id": q.id, "qtype": q.qtype, "title": q.title}
        if q.qtype in ("single", "multiple"):
            rows = (
                db.session.query(Option.content, func.count(Answer.id))
                .outerjoin(Answer, Answer.option_id == Option.id)
                .filter(Option.question_id == q.id)
                .group_by(Option.id, Option.content, Option.sort_order)
                .order_by(Option.sort_order)
                .all()
            )
            item["options"] = [{"name": c, "value": n} for c, n in rows]
        else:
            texts = (
                db.session.query(Answer.text_answer)
                .filter(Answer.question_id == q.id, Answer.text_answer.isnot(None))
                .order_by(Answer.id)
                .all()
            )
            item["texts"] = [t[0] for t in texts]
        questions.append(item)

    return jsonify(ok=True, total=total, questions=questions)


@bp.route("/survey/<int:survey_id>/export.csv")
@login_required
def export_csv(survey_id):
    survey = _own_survey(survey_id)
    questions = list(survey.questions)

    # 一次性取全部答案，在内存里按提交分组（导出场景数据量可控）
    answers = Answer.query.filter_by(survey_id=survey.id).all()
    option_map = {
        o.id: o.content
        for q in questions for o in q.options
    }
    by_submission = {}
    for a in answers:
        cell = by_submission.setdefault(a.submission_id, {}).setdefault(a.question_id, [])
        if a.option_id is not None:
            cell.append(option_map.get(a.option_id, ""))
        elif a.text_answer:
            cell.append(a.text_answer)

    submissions = (
        Submission.query.filter_by(survey_id=survey.id)
        .order_by(Submission.id).all()
    )

    buf = io.StringIO()
    buf.write("\ufeff")  # UTF-8 BOM：Excel 识别编码的关键
    writer = csv.writer(buf)
    writer.writerow(["提交编号", "提交时间"] + [q.title for q in questions])
    for s in submissions:
        row = [s.id, s.created_at.strftime("%Y-%m-%d %H:%M:%S")]
        for q in questions:
            row.append("；".join(by_submission.get(s.id, {}).get(q.id, [])))
        writer.writerow(row)

    return Response(
        buf.getvalue(), mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition":
                 f"attachment; filename=survey_{survey.id}_result.csv"},
    )