# -*- coding: utf-8 -*-
"""数据库模型（6 张表）。

设计要点：
- 多选题答案"一行一选项"存储，统计时 GROUP BY option_id 即可，避免逗号拼接。
- Submission 表记录一次完整提交，(survey_id, submitter_key) 唯一索引做防重复。
- submitter_key 优先取浏览器 localStorage 的 UUID，无 JS 时退化为 IP。
"""
from datetime import datetime

from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


class User(db.Model):
    __tablename__ = "user"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)

    surveys = db.relationship("Survey", backref="creator", lazy=True)

    def set_password(self, raw: str):
        self.password_hash = generate_password_hash(raw)

    def check_password(self, raw: str) -> bool:
        return check_password_hash(self.password_hash, raw)


class Survey(db.Model):
    __tablename__ = "survey"
    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(db.String(36), unique=True, nullable=False)  # 填写链接标识
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    deadline = db.Column(db.DateTime, nullable=True)  # 为空表示不设截止
    status = db.Column(db.String(10), default="open")  # open / closed
    creator_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)

    questions = db.relationship(
        "Question", backref="survey", lazy=True,
        cascade="all, delete-orphan", order_by="Question.sort_order",
    )
    submissions = db.relationship(
        "Submission", backref="survey", lazy=True, cascade="all, delete-orphan"
    )

    @property
    def is_expired(self) -> bool:
        return self.deadline is not None and datetime.now() > self.deadline

    @property
    def accept_answer(self) -> bool:
        """是否还能接收填写：状态开放且未过截止时间。"""
        return self.status == "open" and not self.is_expired


class Question(db.Model):
    __tablename__ = "question"
    id = db.Column(db.Integer, primary_key=True)
    survey_id = db.Column(db.Integer, db.ForeignKey("survey.id"), nullable=False)
    qtype = db.Column(db.String(10), nullable=False)  # single / multiple / text
    title = db.Column(db.String(300), nullable=False)
    required = db.Column(db.Boolean, default=True)
    sort_order = db.Column(db.Integer, default=0)

    options = db.relationship(
        "Option", backref="question", lazy=True,
        cascade="all, delete-orphan", order_by="Option.sort_order",
    )
    answers = db.relationship(
        "Answer", backref="question", lazy=True, cascade="all, delete-orphan"
    )


class Option(db.Model):
    __tablename__ = "option"
    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey("question.id"), nullable=False)
    content = db.Column(db.String(200), nullable=False)
    sort_order = db.Column(db.Integer, default=0)


class Submission(db.Model):
    __tablename__ = "submission"
    __table_args__ = (
        db.UniqueConstraint("survey_id", "submitter_key", name="uq_survey_submitter"),
    )
    id = db.Column(db.Integer, primary_key=True)
    survey_id = db.Column(db.Integer, db.ForeignKey("survey.id"), nullable=False)
    submitter_key = db.Column(db.String(64), nullable=False)  # 浏览器 UUID 或 ip:xxx
    ip = db.Column(db.String(45))
    created_at = db.Column(db.DateTime, default=datetime.now)

    answers = db.relationship(
        "Answer", backref="submission", lazy=True, cascade="all, delete-orphan"
    )


class Answer(db.Model):
    __tablename__ = "answer"
    id = db.Column(db.Integer, primary_key=True)
    submission_id = db.Column(
        db.Integer, db.ForeignKey("submission.id"), nullable=False
    )
    survey_id = db.Column(db.Integer, db.ForeignKey("survey.id"), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey("question.id"), nullable=False)
    option_id = db.Column(db.Integer, db.ForeignKey("option.id"), nullable=True)
    text_answer = db.Column(db.Text, nullable=True)  # 填空题答案