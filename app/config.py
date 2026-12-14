# -*- coding: utf-8 -*-
"""应用配置：默认按课程要求连接 MySQL；本地开发可用 SQLite 兜底。

切换方式（二选一）：
1. 在 .env 中设置 DATABASE_URL（推荐，见 .env.example）
2. 设置环境变量 SK_DEV_SQLITE=1 强制使用 SQLite（仅开发调试用）
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")

    # 课程要求 MySQL；账号密码请通过 .env 覆盖，不要提交真实凭据
    DEFAULT_MYSQL = (
        "mysql+pymysql://root:123456@127.0.0.1:3306/sk3017_survey?charset=utf8mb4"
    )
    SQLITE_URL = "sqlite:///" + str(BASE_DIR / "instance" / "dev.db")

    if os.environ.get("SK_DEV_SQLITE") == "1":
        SQLALCHEMY_DATABASE_URI = SQLITE_URL
    else:
        SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", DEFAULT_MYSQL)

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # MySQL 连接保活，避免长时间空闲后 "MySQL server has gone away"
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True, "pool_recycle": 280}

    MAX_CONTENT_LENGTH = 2 * 1024 * 1024  # 请求体上限 2MB，防超大提交