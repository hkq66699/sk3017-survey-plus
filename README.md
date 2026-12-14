课程设计选题：题目一-在线投票与问卷系统

# 轻问卷 · 在线投票与问卷系统

SK3017《Python Web 企业级项目开发》课程设计（2026-2027 第一学期，路线 B：题库选题 + AI Coding）。

基于 **Flask + MySQL + ECharts** 的在线问卷系统：创建者建卷、生成链接，填写者免登录填写（每人限一次），统计端实时出图并支持 CSV 导出。

## 功能清单

| 模块 | 功能 |
|---|---|
| 用户 | 注册、登录、退出（仅登录用户可建卷） |
| 问卷管理 | 创建 / 编辑（截止前）/ 关闭与重新开放 / 删除；一键复制填写链接 |
| 题型 | 单选、多选、**填空（加分项）**；必填校验；题目排序 |
| 模板 | **活动报名 / 满意度调查两套模板一键建卷（加分项）** |
| 填写端 | 免登录；浏览器 UUID + IP 兜底防重复；截止/关闭后自动停收；提交后"感谢参与" |
| 统计端 | 单选饼图 + 多选横向条形图（ECharts，服务端 SQL 实时聚合）；填空题答案列表；CSV 导出（UTF-8 BOM，Excel 无乱码） |

## 快速运行

### 1. 安装依赖

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. 初始化数据库（课程要求 MySQL）

```bash
mysql -u root -p < database/schema.sql
copy .env.example .env      # Windows；Linux/macOS 用 cp
# 编辑 .env，把 DATABASE_URL 里的密码改成你自己的
```

> 本地暂时没装 MySQL？在 `.env` 中设置 `SK_DEV_SQLITE=1` 可先用 SQLite 跑通全部功能（表结构由 ORM 自动创建）。**验收/提交演示请使用 MySQL。**
>
> 已验证环境：MySQL 8.4.13（Windows）。MySQL 8.4 默认 caching_sha2_password 认证，依赖清单中的 `cryptography` 为 PyMySQL 必需，请勿移除。

### 3. 造测试数据

```bash
python database/seed.py
```

生成测试账号与两份问卷：
- 测试账号：**demo / 123456**
- 问卷一「校园活动满意度调查」：**12 人填写**（满足验收要求），含单选/多选/填空
- 问卷二「活动报名」：模板卷，0 份提交，用于演示填写流程

seed 结束时会打印两份问卷的填写链接 `/s/<uuid>`。

### 4. 启动

```bash
python run.py
```

浏览器访问 http://127.0.0.1:5000

### 5. 一键自测（可选）

服务启动状态下，另开终端执行：

```bash
python tests/smoke_test.py
```

覆盖 14 项验收点：登录/错误密码、建卷、免登录填写、防重复、必填校验、统计数字核对、CSV BOM、关闭停收、未登录拦截、越权 403、删除。

## 演示路径（对应验收要求）

1. 登录 demo/123456 → 进入「我的问卷」
2. 「新建问卷」或点模板按钮 → 添加单选/多选/填空题 → 保存
3. 列表页点「复制链接」→ 无痕窗口打开链接（模拟另一位用户）
4. 填写提交 → 显示「感谢参与」；再次提交 → 提示「你已经填写过啦」
5. 回到列表点「统计」→ 查看饼图/条形图实时数据 → 「导出 CSV」用 Excel 打开验证无乱码

异常场景演示：必填留空提交、截止后访问链接、删除问卷二次确认。

## 项目结构

```
sk3017-survey-plus/
├── README.md
├── requirements.txt
├── run.py                  # 启动入口
├── .env.example            # 配置模板（真实 .env 不入库）
├── app/
│   ├── __init__.py         # 应用工厂
│   ├── config.py           # 配置（MySQL 默认 / SQLite 开发兜底）
│   ├── models.py           # 6 张表的 ORM 模型
│   ├── auth.py             # 注册/登录/退出
│   ├── survey.py           # 问卷管理 + 模板
│   ├── fill.py             # 免登录填写 + 防重复
│   ├── stats.py            # 聚合统计 + CSV 导出
│   ├── utils.py            # 登录校验装饰器
│   ├── templates/          # Jinja2 页面
│   └── static/             # 样式 / 编辑器 JS / 本地 ECharts
├── database/
│   ├── schema.sql          # MySQL 建库建表
│   └── seed.py             # 测试数据（12 人填写）
├── tests/
│   └── smoke_test.py       # 接口级冒烟测试（14 项验收点）
├── docs/
│   ├── 设计文档.md          # ER 图、表结构、流程、聚合 SQL
│   ├── DEVELOPMENT_LOG.md  # 开发日志
│   ├── DEBUG_LOG.md        # Debug 日志
│   └── AI协作记录.md        # 提示词与采纳过程
└── screenshots/            # 功能演示截图
```

## 技术说明

- ECharts 已下载到 `app/static/vendor/`，**离线环境也能出图**（文件缺失时自动回退 CDN）。
- 统计聚合全部在服务端 SQL 完成（`GROUP BY + COUNT`，选择题 LEFT JOIN 保证 0 票选项也显示）。
- 防重复提交：浏览器 localStorage UUID 为主标识 + 数据库唯一索引兜底；不单纯按 IP 判重（校园网 NAT 会误伤），详见设计文档。
- 密码使用 Werkzeug PBKDF2 哈希存储；所有查询走 ORM 参数化，无 SQL 拼接。