# -*- coding: utf-8 -*-
"""seed 脚本：生成测试账号 + 2 份问卷 + 12 人填写数据。

用法（在项目根目录）：
    python database/seed.py            # 使用当前配置的数据库
    SK_DEV_SQLITE=1 python database/seed.py   # 开发模式（SQLite）

测试账号：demo / 123456
验收要求：至少 1 份问卷含 10 人以上填写 -> 本脚本为问卷一生成 12 份提交。
答案分布使用固定随机种子，重复执行结果可复现（先清空旧数据再重建）。
"""
import random
import sys
import uuid as uuidlib
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app
from app.models import Answer, Option, Question, Submission, Survey, User, db

random.seed(3017)

app = create_app()

with app.app_context():
    # 清空旧数据（按外键依赖顺序）
    Answer.query.delete()
    Submission.query.delete()
    Option.query.delete()
    Question.query.delete()
    Survey.query.delete()
    User.query.delete()
    db.session.commit()

    demo = User(username="demo")
    demo.set_password("123456")
    db.session.add(demo)
    db.session.flush()

    # ---------- 问卷一：校园活动满意度调查（3 题，12 人填写） ----------
    s1 = Survey(uuid=str(uuidlib.uuid4()), title="校园活动满意度调查",
                description="感谢参加本次校园活动，花 1 分钟告诉我们你的感受吧！",
                deadline=datetime.now() + timedelta(days=30),
                creator_id=demo.id)
    db.session.add(s1)
    db.session.flush()

    q1 = Question(survey_id=s1.id, qtype="single", required=True, sort_order=0,
                  title="你对本次活动的总体满意度")
    q2 = Question(survey_id=s1.id, qtype="multiple", required=True, sort_order=1,
                  title="你觉得做得好的方面（可多选）")
    q3 = Question(survey_id=s1.id, qtype="text", required=False, sort_order=2,
                  title="其他建议或想说的话")
    db.session.add_all([q1, q2, q3])
    db.session.flush()

    q1_opts = ["非常满意", "满意", "一般", "不满意"]
    q2_opts = ["内容质量", "组织安排", "现场氛围", "后勤保障"]
    q1_ids, q2_ids = [], []
    for i, c in enumerate(q1_opts):
        o = Option(question_id=q1.id, content=c, sort_order=i)
        db.session.add(o); db.session.flush(); q1_ids.append(o.id)
    for i, c in enumerate(q2_opts):
        o = Option(question_id=q2.id, content=c, sort_order=i)
        db.session.add(o); db.session.flush(); q2_ids.append(o.id)

    comments = [
        "希望下次活动时间长一点", "抽奖环节很有意思！", "场地有点挤",
        "主持人很棒", "希望多一些互动环节", "下次还想来",
        "签到流程可以再快一点", "", "音响效果不错", "",
        "建议提前发活动流程", "志愿者辛苦了！",
    ]
    # 12 份提交：满意度按 5/4/2/1 分布，多选随机 1~3 项
    weights = [0] * 5 + [1] * 4 + [2] * 2 + [3]
    for i in range(12):
        sub = Submission(survey_id=s1.id, submitter_key=f"seed-user-{i:02d}",
                         ip=f"10.0.0.{i + 2}",
                         created_at=datetime.now() - timedelta(hours=24 - i))
        db.session.add(sub)
        db.session.flush()
        db.session.add(Answer(submission_id=sub.id, survey_id=s1.id,
                              question_id=q1.id, option_id=q1_ids[weights[i]]))
        for oid in random.sample(q2_ids, random.randint(1, 3)):
            db.session.add(Answer(submission_id=sub.id, survey_id=s1.id,
                                  question_id=q2.id, option_id=oid))
        if comments[i]:
            db.session.add(Answer(submission_id=sub.id, survey_id=s1.id,
                                  question_id=q3.id, text_answer=comments[i]))

    # ---------- 问卷二：活动报名（模板生成，含填空题，0 份提交） ----------
    s2 = Survey(uuid=str(uuidlib.uuid4()), title="活动报名",
                description="请填写以下信息完成报名",
                creator_id=demo.id)
    db.session.add(s2)
    db.session.flush()
    tpl = [
        ("text", "你的姓名", True, []),
        ("text", "联系方式（手机/微信）", True, []),
        ("single", "你想参加的场次", True, ["上午场", "下午场", "晚场"]),
        ("multiple", "你感兴趣的环节（可多选）", False,
         ["主题分享", "互动游戏", "自由交流", "抽奖"]),
    ]
    for qi, (qtype, title, required, opts) in enumerate(tpl):
        q = Question(survey_id=s2.id, qtype=qtype, title=title,
                     required=required, sort_order=qi)
        db.session.add(q)
        db.session.flush()
        for oi, c in enumerate(opts):
            db.session.add(Option(question_id=q.id, content=c, sort_order=oi))

    db.session.commit()

    print("seed 完成！")
    print(f"测试账号：demo / 123456")
    print(f"问卷一（12 份提交）：{s1.title}  填写链接 /s/{s1.uuid}")
    print(f"问卷二（0 份提交）：{s2.title}  填写链接 /s/{s2.uuid}")