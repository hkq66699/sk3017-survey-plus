# -*- coding: utf-8 -*-
"""冒烟测试：用标准库跑通验收全流程（服务需先在 127.0.0.1:5000 启动）。

用法：python tests/smoke_test.py
覆盖：登录/错误密码 → 建卷 → 免登录填写 → 防重复 → 必填校验 →
      统计聚合数字核对 → CSV BOM → 关闭停收 → 未登录拦截 → 删除。
"""
import http.cookiejar
import json
import re
import sys
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:5000"
passed, failed = [], []


def check(name, cond, detail=""):
    (passed if cond else failed).append(name)
    print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail and not cond else ""))


def opener():
    return urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def get(op, path):
    with op.open(BASE + path) as r:
        return r.status, r.read().decode("utf-8"), r.url


def post_form(op, path, data):
    body = urllib.parse.urlencode(data, doseq=True).encode()
    with op.open(BASE + path, data=body) as r:
        return r.status, r.read().decode("utf-8"), r.url


def post_json(op, path, payload):
    req = urllib.request.Request(
        BASE + path, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with op.open(req) as r:
        return r.status, json.loads(r.read().decode("utf-8"))


def main():
    creator = opener()   # 创建者（带登录 Cookie）
    anon = opener()      # 匿名填写者（独立 Cookie）

    # 1. 登录
    st, html, url = post_form(creator, "/login",
                              {"username": "demo", "password": "123456"})
    check("demo 登录进入列表页", "我的问卷" in html and "校园活动满意度调查" in html)
    st, html, _ = post_form(opener(), "/login",
                            {"username": "demo", "password": "wrong"})
    check("错误密码被拒", "用户名或密码错误" in html)

    # 2. 建卷（单选+多选+填空）
    payload = {
        "title": "冒烟测试问卷", "description": "自动验证用", "deadline": "",
        "questions": [
            {"qtype": "single", "title": "单选Q", "required": True,
             "options": ["A", "B"]},
            {"qtype": "multiple", "title": "多选Q", "required": True,
             "options": ["X", "Y", "Z"]},
            {"qtype": "text", "title": "填空Q", "required": False, "options": []},
        ],
    }
    st, data = post_json(creator, "/survey/save", payload)
    check("创建问卷返回 ok+链接", data.get("ok") and data.get("fill_url"))
    sid = data["id"]
    fill_path = urllib.parse.urlparse(data["fill_url"]).path

    # 3. 匿名打开填写页，解析题目与选项 id
    st, html, _ = get(anon, fill_path)
    check("免登录可打开填写页", st == 200 and "冒烟测试问卷" in html)
    qids = re.findall(r'name="q(\d+)"', html)
    ordered = list(dict.fromkeys(qids))  # 按出现顺序去重：单选/多选/填空
    single_qid, multi_qid, text_qid = ordered[0], ordered[1], ordered[2]
    single_oid = re.search(rf'name="q{single_qid}" value="(\d+)"', html).group(1)
    multi_oids = re.findall(rf'name="q{multi_qid}" value="(\d+)"', html)[:2]

    # 4. 提交 → 感谢页
    form = {"submitter_key": "smoke-key-001",
            f"q{single_qid}": single_oid,
            f"q{multi_qid}": multi_oids,
            f"q{text_qid}": "自动测试留言"}
    st, html, url = post_form(anon, fill_path + "/submit", form)
    check("提交成功跳转感谢页", "感谢参与" in html)

    # 5. 重复提交被拦
    st, html, _ = post_form(anon, fill_path + "/submit", form)
    check("重复提交被拦截", "你已经填写过啦" in html)

    # 6. 必填留空 → 400
    anon2 = opener()
    try:
        post_form(anon2, fill_path + "/submit",
                  {"submitter_key": "smoke-key-002", f"q{text_qid}": ""})
        check("必填校验返回400", False, "未抛 HTTPError")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8")
        check("必填校验返回400", e.code == 400 and "为必填项" in body)

    # 7. seed 问卷统计：12 人，单选分布 5/4/2/1
    st, body, _ = get(creator, "/survey/1/stats/data")
    data = json.loads(body)
    single = next(q for q in data["questions"] if q["qtype"] == "single")
    counts = [o["value"] for o in single["options"]]
    check("统计回收数=12", data["total"] == 12, str(data["total"]))
    check("单选票数=5/4/2/1", counts == [5, 4, 2, 1], str(counts))

    # 8. CSV BOM
    with creator.open(BASE + "/survey/1/export.csv") as r:
        raw = r.read()
    check("CSV 带 UTF-8 BOM", raw[:3] == b"\xef\xbb\xbf")

    # 9. 关闭后停收，再重新开放
    post_json(creator, f"/survey/{sid}/toggle", {})
    st, html, _ = get(opener(), fill_path)
    check("关闭后显示问卷已结束", "问卷已结束" in html)
    post_json(creator, f"/survey/{sid}/toggle", {})

    # 10. 未登录访问统计 → 跳登录
    st, html, url = get(opener(), "/survey/1/stats/data")
    check("未登录访问统计被拦", "/login" in url)

    # 11. 越权：注册新用户尝试删 demo 的问卷
    other = opener()
    post_form(other, "/register", {"username": "smoke_other",
                                   "password": "abc12345", "password2": "abc12345"})
    post_form(other, "/login", {"username": "smoke_other", "password": "abc12345"})
    try:
        post_json(other, f"/survey/{sid}/delete", {})
        check("越权删除返回403", False, "未抛 HTTPError")
    except urllib.error.HTTPError as e:
        check("越权删除返回403", e.code == 403)

    # 12. 删除测试问卷（清理）
    st, data = post_json(creator, f"/survey/{sid}/delete", {})
    check("创建者可删除问卷", data.get("ok") is True)

    print(f"\n结果：{len(passed)} 通过 / {len(failed)} 失败")
    if failed:
        print("失败项：" + ", ".join(failed))
        sys.exit(1)


if __name__ == "__main__":
    main()