# -*- coding: utf-8 -*-
"""应用工厂：创建 Flask 实例、注册蓝图、统一错误处理。"""
from flask import Flask, render_template

from .config import Config
from .models import db


def create_app(config_class=Config):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)

    db.init_app(app)

    from .auth import bp as auth_bp
    from .survey import bp as survey_bp
    from .fill import bp as fill_bp
    from .stats import bp as stats_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(survey_bp)
    app.register_blueprint(fill_bp)
    app.register_blueprint(stats_bp)

    @app.errorhandler(404)
    def not_found(e):
        return render_template("error.html", code=404, msg="页面不存在"), 404

    @app.errorhandler(413)
    def too_large(e):
        return render_template("error.html", code=413, msg="提交内容过大"), 413

    with app.app_context():
        db.create_all()

    return app