# backend/db.py
"""SQLAlchemy 数据库连接（MySQL / PyMySQL）。

✅ 推荐配置方式（任选其一）：
1) 环境变量 DATABASE_URL（最推荐）
   mysql+pymysql://user:pass@127.0.0.1:3306/helmet_vest?charset=utf8mb4

2) 环境变量拆分：DB_HOST / DB_PORT / DB_USER / DB_PASSWORD / DB_NAME

如果出现 Access denied (1045)：
- 说明 DB_USER/DB_PASSWORD 不对，或者 MySQL 用户权限没授权。
"""

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


def build_database_url() -> str:
    url = os.getenv("DATABASE_URL")
    if url:
        return url

    host = os.getenv("DB_HOST", "127.0.0.1")
    port = os.getenv("DB_PORT", "3306")
    user = os.getenv("DB_USER", "root")
    password = os.getenv("DB_PASSWORD", "123456")
    name = os.getenv("DB_NAME", "helmet_vest")

    # 注意：必须带 charset=utf8mb4，避免中文乱码
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{name}?charset=utf8mb4"


DATABASE_URL = build_database_url()

# SQLAlchemy 2.0：create_engine 只接收 1 个位置参数（url），其余要用关键字参数
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=3600,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
