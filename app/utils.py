# -*- coding: utf-8 -*-
"""通用小工具：登录校验装饰器、当前用户。"""
from functools import wraps

from flask import g, redirect, session, url_for, flash

from .models import User


def load_current_user():
    g.user = None
    uid = session.get("uid")
    if uid:
        g.user = User.query.get(uid)


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if g.user is None:
            flash("请先登录", "warning")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapper