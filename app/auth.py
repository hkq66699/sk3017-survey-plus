# -*- coding: utf-8 -*-
"""用户模块：注册 / 登录 / 退出。只有登录用户（创建者）才能建问卷。"""
import re

from flask import (
    Blueprint, flash, g, redirect, render_template, request, session, url_for,
)

from .models import User, db
from .utils import load_current_user

bp = Blueprint("auth", __name__)


@bp.before_app_request
def before_request():
    load_current_user()


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        password2 = request.form.get("password2", "")

        error = None
        if not re.fullmatch(r"[A-Za-z0-9_\u4e00-\u9fa5]{2,20}", username):
            error = "用户名需为 2~20 位字母/数字/下划线/中文"
        elif len(password) < 6:
            error = "密码至少 6 位"
        elif password != password2:
            error = "两次输入的密码不一致"
        elif User.query.filter_by(username=username).first():
            error = "该用户名已被注册"

        if error:
            flash(error, "danger")
        else:
            user = User(username=username)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash("注册成功，请登录", "success")
            return redirect(url_for("auth.login"))
    return render_template("auth/register.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first()
        if user is None or not user.check_password(password):
            flash("用户名或密码错误", "danger")
        else:
            session.clear()
            session["uid"] = user.id
            return redirect(url_for("survey.dashboard"))
    return render_template("auth/login.html")


@bp.route("/logout")
def logout():
    session.clear()
    flash("已退出登录", "info")
    return redirect(url_for("auth.login"))