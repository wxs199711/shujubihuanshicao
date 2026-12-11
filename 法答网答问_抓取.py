# -*- coding: utf-8 -*-
"""
最高人民法院官网「法答网精选答问」增量抓取脚本
================================================

目标站点：https://www.court.gov.cn/zixun/gengduo/24.html（法院资讯列表）

功能：
  1. 逐页扫描资讯列表，筛出标题含「法答网」的条目；
  2. 抓取每条详情页的标题、发布日期、来源与正文，按批存为 Markdown；
  3. 依据 state.json 做增量更新——已抓过的不再重复抓，只补新增；
  4. 自动重建「索引.md / 索引.csv / 全集.md」。

依赖：仅 Python 3.8+ 标准库，无需 pip 安装任何东西。

命令行参数（一般不需要）：
  --full        全量重扫所有列表页（仍只抓缺失条目）
  --refetch     强制重新抓取已有条目（覆盖本地文件）
  --pages N     只扫描前 N 页（调试用）
  --delay 0.6   每次请求间隔秒数

作者：Eva（为王律师定制）
"""

import os
import re
import sys
import csv
import json
import time
import ssl
import html as htmlmod
import urllib.request
import urllib.error
import urllib.parse
from datetime import datetime

# ---------------------------------------------------------------- 基础配置

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

SITE = "https://www.court.gov.cn"
LIST_URL = SITE + "/zixun/gengduo/24{}.html"      # {} 为空=第1页，否则 "_2"
KEYWORD = "法答网精选答问"                          # 列表页标题筛选关键词（只收答问答，不收相关新闻）

DIR_ARTICLES = os.path.join(BASE_DIR, "答问原文")
DIR_LOGS = os.path.join(BASE_DIR, "日志")
STATE_FILE = os.path.join(BASE_DIR, "state.json")
INDEX_MD = os.path.join(BASE_DIR, "法答网答问索引.md")
INDEX_CSV = os.path.join(BASE_DIR, "法答网答问索引.csv")
FULL_MD = os.path.join(BASE_DIR, "法答网答问全集.md")

DELAY = 0.6           # 每次 HTTP 请求间隔（秒），避免给对方服务器压力
TIMEOUT = 25          # 单次请求超时
RETRY = 3             # 失败重试次数
STOP_AFTER_COVERED_PAGES = 4   # 增量模式：连续多少页已被上次覆盖则停止

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

_log_fp = None


# ---------------------------------------------------------------- 工具函数

def init_console():
    """保证中文输出不乱码：中文控制台按 GBK 原样输出，管道/重定向时用 UTF-8。"""
    enc = ""
    try:
        enc = (sys.stdout.encoding or "").lower()
        interactive = sys.stdout.isatty()
    except Exception:
        interactive = False
    gbk_like = enc in ("cp936", "gbk", "gb2312", "gb18030")
    target = None if (interactive and gbk_like) else "utf-8"
    for stream in (sys.stdout, sys.stderr):
        try:
            if target:
                stream.reconfigure(encoding=target, errors="replace")
            else:
                stream.reconfigure(errors="replace")
        except Exception:
            pass


def log(msg, level="信息"):
    line = "[%s] [%s] %s" % (datetime.now().strftime("%H:%M:%S"), level, msg)
    print(line, flush=True)
    if _log_fp:
        _log_fp.write(line + "\n")
        _log_fp.flush()


def open_log():
    global _log_fp
    os.makedirs(DIR_LOGS, exist_ok=True)
    path = os.path.join(DIR_LOGS, "抓取日志_%s.log" % datetime.now().strftime("%Y%m%d"))
    _log_fp = open(path, "a", encoding="utf-8")


def http_get(url, referer=None):
    """带重试的 GET，返回解码后的文本。"""
    headers = {
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Connection": "close",
    }
    if referer:
        headers["Referer"] = referer

    last_err = None
    for attempt in range(1, RETRY + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            ctx = ssl.create_default_context()
            # 政务网站证书链偶有缺失，关闭校验以保证可用性（仅读取公开页面）
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            with urllib.request.urlopen(req, timeout=TIMEOUT, context=ctx) as resp:
                raw = resp.read()
                charset = resp.headers.get_content_charset()
                if not charset:
                    head = raw[:2048].decode("ascii", errors="ignore").lower()
                    m = re.search(r'charset=["\']?([\w\-]+)', head)
                    charset = m.group(1) if m else "utf-8"
                if charset.lower() in ("gb2312", "gbk", "gb18030"):
                    charset = "gb18030"
                return raw.decode(charset, errors="ignore")
        except Exception as e:
            last_err = e
            if attempt < RETRY:
                wait = attempt * 2
                log("请求失败（第 %d 次）：%s → %ds 后重试" % (attempt, e, wait), "警告")
                time.sleep(wait)
    raise RuntimeError("请求失败：%s（%s）" % (url, last_err))


def html_to_text(s):
    """HTML 片段转纯文本，保留换行语义。"""
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", s, flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"</(p|div|li|tr|h[1-6]|td)>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = htmlmod.unescape(s)
    s = s.replace("\u3000", " ").replace("\xa0", " ").replace("\u200b", "")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def clean_line(s):
    return re.sub(r"\s+", " ", s or "").strip()


def clean_title(t):
    """标题规范化：去掉标点两侧的多余空格，如“（第三十八批） ——刑事”"""
    t = clean_line(t)
    t = re.sub(r"\s*([（）【】《》、，。：；！？])\s*", r"\1", t)
    return t


def safe_filename(name, limit=80):
    name = re.sub(r"[\\/:*?\"<>|\r\n\t]", "_", name)
    name = clean_line(name).strip(". ")          # 去掉结尾句点/空格
    if len(name) > limit:
        name = name[:limit].rstrip(". ")
    return name or "未命名"


# ---------------------------------------------------------------- 解析列表页

ITEM_RE = re.compile(
    r'<li>\s*<a\s+title="(?P<title>.*?)"\s+target="_blank"\s+href="(?P<href>[^"]+)"'
    r'[^>]*>.*?</a>\s*<i class="date">(?P<date>[^<]*)</i>',
    re.S | re.I,
)


def parse_list(html):
    """返回 [(标题, 绝对链接, 日期)]"""
    out = []
    for m in ITEM_RE.finditer(html):
        title = clean_line(htmlmod.unescape(m.group("title")))
        href = m.group("href").strip()
        if href.startswith("/"):
            href = SITE + href
        date = clean_line(m.group("date"))
        out.append({"title": title, "url": href, "date": date})
    return out


def parse_total_pages(html):
    pages = [int(x) for x in re.findall(r"/zixun/gengduo/24_(\d+)\.html", html)]
    return max(pages) if pages else 1


def list_url(page):
    return LIST_URL.format("" if page == 1 else "_%d" % page)


# ---------------------------------------------------------------- 解析详情页

def extract_zoom(html):
    """按 div 深度匹配，取出 id="zoom" 容器的内部 HTML。"""
    m = re.search(r'<div[^>]*id="zoom"[^>]*>', html, re.I)
    if not m:
        return None
    start = m.end()
    depth = 1
    for tm in re.finditer(r"<div\b|</div>", html[start:], re.I):
        depth += -1 if tm.group(0).startswith("</") else 1
        if depth == 0:
            return html[start:start + tm.start()]
    return html[start:]


def parse_detail(html):
    """解析详情页，返回 dict(title, source, pubtime, body_html)"""
    d = {"title": "", "source": "", "pubtime": "", "body_html": ""}

    m = re.search(r'<div class="detail"[^>]*>.*?<div class="title">(.*?)</div>', html, re.S)
    if m:
        d["title"] = clean_line(html_to_text(m.group(1)))

    m = re.search(r"<li[^>]*>\s*来源：(.*?)</li>", html, re.S)
    if m:
        d["source"] = clean_line(html_to_text(m.group(1)))

    m = re.search(r"发布时间：\s*([0-9]{4}-[0-9]{1,2}-[0-9]{1,2}(?:\s+[0-9:]+)?)", html)
    if m:
        d["pubtime"] = clean_line(m.group(1))

    body = extract_zoom(html)
    d["body_html"] = body or ""
    return d


def build_body_markdown(body_html):
    """
    把正文 HTML 转成结构化 Markdown：
      以「问题N」开头的加粗段落 → 二级标题
      其他加粗短行（如“开栏语”）→ 加粗行
      其余段落原样保留
    """
    if not body_html:
        return ""
    # 先按 <br> 和块级结束标签切段
    raw = re.sub(r"<br\s*/?>", "\n", body_html, flags=re.I)
    raw = re.sub(r"</(p|div)>", "\n", raw, flags=re.I)
    chunks = re.split(r"\n+", raw)

    blocks = []
    for chunk in chunks:
        strong = bool(re.search(r"<strong|<b>", chunk, re.I))
        text = html_to_text(chunk)
        if not text:
            continue
        blocks.append((strong, text))

    lines = []
    for strong, text in blocks:
        if strong and re.match(r"^问题\s*[0-9一二三四五六七八九十]+", text):
            lines.append("## " + text)
        elif strong and len(text) <= 40:
            lines.append("**" + text + "**")
        else:
            lines.append(text)
    return "\n\n".join(lines).strip()


def extract_batch(title):
    m = re.search(r"第\s*([一二三四五六七八九十百零〇0-9]+)\s*批", title)
    return ("第%s批" % m.group(1)) if m else ""


# ---------------------------------------------------------------- 状态管理

def load_state():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                st = json.load(f)
            st.setdefault("items", {})
            return st
        except Exception as e:
            log("state.json 读取失败，将按首次运行处理：%s" % e, "警告")
    return {"version": 1, "items": {}, "last_list_date": "", "last_run": ""}


def save_state(state):
    state["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(tmp, STATE_FILE)


def article_path(rec):
    return os.path.join(BASE_DIR, rec["file"].replace("/", os.sep))


def normalize_records(state):
    """把历史记录里标题标点两侧多余的空格清掉，同步重命名本地文件。"""
    n = 0
    for rec in state["items"].values():
        new_title = clean_title(rec.get("title", ""))
        if new_title == rec.get("title"):
            continue
        old_path = article_path(rec)
        rec["title"] = new_title
        rec["batch"] = extract_batch(new_title)
        prefix = (rec.get("date") + "_") if rec.get("date") else ""
        fname = safe_filename(prefix + new_title) + ".md"
        new_rel = os.path.join("答问原文", fname)
        new_path = os.path.join(BASE_DIR, new_rel)
        if os.path.exists(old_path) and old_path != new_path:
            try:
                os.replace(old_path, new_path)
                with open(new_path, "r", encoding="utf-8") as f:
                    doc = f.read()
                doc = re.sub(r"\A#[^\n]*", "# " + new_title, doc, count=1)
                with open(new_path, "w", encoding="utf-8") as f:
                    f.write(doc)
            except OSError as e:
                log("重命名失败：%s（%s）" % (old_path, e), "警告")
        rec["file"] = new_rel.replace(os.sep, "/")
        n += 1
    return n


def prune_state(state):
    """剔除不再符合筛选关键词的历史记录（含本地文件），返回被剔除的标题。"""
    removed = []
    for rid, rec in list(state["items"].items()):
        if KEYWORD not in rec.get("title", ""):
            p = article_path(rec)
            if os.path.exists(p):
                try:
                    os.remove(p)
                except OSError as e:
                    log("删除文件失败：%s（%s）" % (p, e), "警告")
            del state["items"][rid]
            removed.append(rec.get("title", rid))
    return removed


# ---------------------------------------------------------------- 抓取与落盘

def write_article(rec, detail):
    """把一条答问写成 Markdown 文件，返回相对路径。"""
    os.makedirs(DIR_ARTICLES, exist_ok=True)
    batch = extract_batch(rec["title"])
    prefix = rec["date"] + "_" if rec["date"] else ""
    fname = safe_filename(prefix + rec["title"]) + ".md"
    rel = os.path.join("答问原文", fname)
    path = os.path.join(BASE_DIR, rel)

    # 同名不同篇（极少见）时追加 id 区分
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            if rec["url"] not in f.read(2000):
                base, ext = os.path.splitext(fname)
                fname = "%s_%s%s" % (base, rec["id"], ext)
                rel = os.path.join("答问原文", fname)
                path = os.path.join(BASE_DIR, rel)

    body = build_body_markdown(detail["body_html"])
    if not body:
        body = "（未解析到正文，请访问原文链接查看）"

    meta = [
        "- **发布日期**：%s" % (rec["date"] or "未知"),
        "- **来源**：%s" % (detail["source"] or "人民法院报"),
        "- **批次**：%s" % (batch or "—"),
        "- **原文链接**：%s" % rec["url"],
        "- **抓取时间**：%s" % datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    ]
    doc = "\n".join([
        "# " + rec["title"],
        "",
        *meta,
        "",
        "> 本文由脚本自动抓取存档，正文源自最高人民法院官网，仅供学习研究使用。",
        "",
        "---",
        "",
        body,
        "",
    ])
    with open(path, "w", encoding="utf-8") as f:
        f.write(doc)
    return rel.replace(os.sep, "/")


def fetch_one(item, state, force=False):
    """抓取单条详情并保存。返回 (是否新增, 记录)。"""
    rid = item["id"]
    old = state["items"].get(rid)
    if old and not force and os.path.exists(article_path(old)):
        return False, old

    html = http_get(item["url"], referer=list_url(1))
    detail = parse_detail(html)
    rec = {
        "id": rid,
        "title": clean_title(item["title"] or detail["title"]),
        "date": (item["date"] or detail["pubtime"][:10] or "").strip(),
        "pubtime": detail["pubtime"],
        "source": detail["source"],
        "url": item["url"],
        "batch": extract_batch(item["title"]),
        "file": "",
    }
    rec["file"] = write_article(rec, detail)
    state["items"][rid] = rec
    return True, rec


# ---------------------------------------------------------------- 索引重建

def rebuild_index(state):
    items = list(state["items"].values())
    items.sort(key=lambda r: (r.get("date", ""), r.get("id", "")), reverse=True)

    # 索引 Markdown
    lines = [
        "# 法答网精选答问索引",
        "",
        "- 更新时间：%s" % datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "- 收录篇数：%d 篇" % len(items),
        "- 数据来源：最高人民法院官网 法院资讯栏目（https://www.court.gov.cn/zixun/gengduo/24.html）",
        "- 说明：本索引由脚本自动生成，正文见「答问原文」文件夹或《法答网答问全集.md》。",
        "",
        "| 序号 | 发布日期 | 批次 | 标题 | 本地文件 | 原文 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for i, r in enumerate(items, 1):
        title = r["title"].replace("|", "\\|")
        fname = os.path.basename(r["file"])
        lines.append("| %d | %s | %s | %s | [%s](答问原文/%s) | [链接](%s) |"
                     % (i, r.get("date", ""), r.get("batch", ""), title,
                        fname, urllib.parse.quote(fname), r["url"]))
    with open(INDEX_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    # 索引 CSV（Excel 可直接打开）
    with open(INDEX_CSV, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["序号", "发布日期", "批次", "标题", "原文链接", "本地文件"])
        for i, r in enumerate(items, 1):
            w.writerow([i, r.get("date", ""), r.get("batch", ""), r["title"],
                        r["url"], r["file"]])

    # 全集
    parts = [
        "# 法答网精选答问合集",
        "",
        "- 更新时间：%s" % datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "- 收录篇数：%d 篇（按发布日期倒序）" % len(items),
        "",
        "## 目录",
        "",
    ]
    for i, r in enumerate(items, 1):
        parts.append("%d. [%s](%s)  <sub>%s</sub>" % (i, r["title"], r["url"], r.get("date", "")))
    parts.append("")
    for r in items:
        p = article_path(r)
        if not os.path.exists(p):
            continue
        with open(p, "r", encoding="utf-8") as f:
            content = f.read()
        parts.append("\n\n---\n")
        parts.append(content.strip())
    with open(FULL_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")

    return len(items)


# ---------------------------------------------------------------- 主流程

def to_date_str(s):
    m = re.search(r"(\d{4}-\d{1,2}-\d{1,2})", s or "")
    if not m:
        return ""
    y, mo, d = m.group(1).split("-")
    return "%s-%02d-%02d" % (y, int(mo), int(d))


def main():
    init_console()
    open_log()

    args = sys.argv[1:]
    full = "--full" in args
    force = "--refetch" in args
    max_pages = None
    if "--pages" in args:
        try:
            max_pages = int(args[args.index("--pages") + 1])
        except Exception:
            pass
    global DELAY
    if "--delay" in args:
        try:
            DELAY = float(args[args.index("--delay") + 1])
        except Exception:
            pass

    os.makedirs(DIR_ARTICLES, exist_ok=True)

    print("=" * 62)
    print("  法答网精选答问 · 增量抓取")
    print("=" * 62)
    log("开始运行，模式：%s" % ("全量扫描" if full else "增量更新"))

    state = load_state()
    known = len(state["items"])
    log("本地已有记录：%d 篇" % known)

    if "--prune" in args:
        removed = prune_state(state)
        if removed:
            log("已剔除 %d 条不符关键词的历史记录：" % len(removed))
            for t in removed:
                log("  剔除：%s" % t)
            save_state(state)
        else:
            log("没有需要剔除的历史记录")

    fixed = normalize_records(state)
    if fixed:
        log("已规范化 %d 条标题格式" % fixed)

    # 1) 探测总页数
    first_html = http_get(list_url(1))
    total_pages = parse_total_pages(first_html)
    if max_pages:
        total_pages = min(total_pages, max_pages)
    log("列表共 %d 页，逐页扫描中……" % total_pages)
    time.sleep(DELAY)

    last_list_date = to_date_str(state.get("last_list_date", ""))
    covered_pages = 0
    scanned = 0
    new_count = 0
    new_recs = []
    latest_seen = ""

    for page in range(1, total_pages + 1):
        html = first_html if page == 1 else http_get(list_url(page))
        items = parse_list(html)
        scanned += 1

        if not items:
            log("第 %d 页未解析到条目，可能已被站点改版影响" % page, "警告")

        # 该页最大日期
        dates = [to_date_str(i["date"]) for i in items if i["date"]]
        page_max = max(dates) if dates else ""
        if page == 1 and page_max:
            latest_seen = page_max

        hits = [i for i in items if KEYWORD in i["title"]]

        page_new = 0
        for it in hits:
            it["id"] = re.search(r"/(\d+)\.html", it["url"])
            it["id"] = it["id"].group(1) if it["id"] else it["url"]
            try:
                added, rec = fetch_one(it, state, force=force)
                if added:
                    new_count += 1
                    page_new += 1
                    new_recs.append(rec)
                    log("  新增：%s  [%s]" % (rec["title"], rec["date"]))
                    save_state(state)          # 断点保护：每抓一条即落盘
                time.sleep(DELAY)
            except Exception as e:
                log("抓取失败：%s → %s" % (it["url"], e), "错误")

        # 增量停止判断：该页所有条目均早于（或等于）上次已覆盖的最新日期
        if not full and last_list_date:
            is_covered = bool(page_max) and page_max <= last_list_date
            if is_covered and page_new == 0:
                covered_pages += 1
            else:
                covered_pages = 0
            if covered_pages >= STOP_AFTER_COVERED_PAGES:
                log("第 %d 页起已无可新增内容（连续 %d 页为历史数据），停止翻页"
                    % (page, covered_pages))
                break

        if page % 20 == 0:
            log("已扫描 %d/%d 页，累计新增 %d 篇" % (page, total_pages, new_count))

        time.sleep(DELAY)

    # 2) 更新状态并重建索引
    if latest_seen and (not state.get("last_list_date") or latest_seen > to_date_str(state["last_list_date"])):
        state["last_list_date"] = latest_seen
    state["total_pages"] = total_pages
    save_state(state)

    count = rebuild_index(state)

    print("-" * 62)
    log("本次扫描 %d 页，新增 %d 篇，累计收录 %d 篇" % (scanned, new_count, count))
    log("输出目录：%s" % BASE_DIR)
    print("-" * 62)
    if new_count:
        print("新增清单：")
        for r in new_recs:
            print("  · [%s] %s" % (r["date"], r["title"]))
    print()
    print("任务完成。可打开《法答网答问索引.md》查看目录。按任意键退出……")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n已手动中断。")
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("\n运行出错：%s" % e)
        input("按回车键退出……")
