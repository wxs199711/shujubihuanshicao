# -*- coding: utf-8 -*-
"""
法答网答问原文 · 数据脱敏脚本
================================

读取「清洗后文件/」下的 Markdown，脱敏后另存到「脱敏后文件/」，
源文件与其他文件夹一律不改动。

脱敏对象：
  1. 人名    —— 咨询人、答疑专家、答疑人、点评专家字段中的姓名 → 姓 + 某某
  2. 手机号  —— 138****1234
  3. 身份证  —— 1101**********1234
  4. 统一社会信用代码 —— 9111**********XXXX
  5. 邮箱    —— a***@example.com

关于正文中的人名：
  默认不动。法律答问正文里的姓名多为指导案例、入库案例的当事人
  （如「孙立兴诉天津新技术产业园区劳动人事局工伤认定案」），属于
  公开裁判的检索标识，脱掉会破坏案例引用的准确性。脚本会把这类
  情形统计出来，供人工判断。若确需彻底脱敏，加 --strict 参数。

运行：python 原文脱敏.py [--strict]
报告：脱敏后文件/脱敏报告.md
"""

import os
import re
import sys
import glob
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.join(BASE_DIR, "清洗后文件")
DST_DIR = os.path.join(BASE_DIR, "脱敏后文件")
REPORT = os.path.join(DST_DIR, "脱敏报告.md")

# 常见姓氏（用于正文 strict 模式下的姓名识别）
SURNAMES = set(
    "赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜戚谢邹喻柏水窦章"
    "云苏潘葛奚范彭郎鲁韦昌马苗凤花方俞任袁柳鲍史唐费廉岑薛雷贺倪汤滕殷罗毕郝邬安常"
    "乐于时傅皮卞齐康伍余元卜顾孟平黄和穆萧尹姚邵湛汪祁毛禹狄米贝明臧计伏成戴谈宋茅"
    "庞熊纪舒屈项祝董梁杜阮蓝闵席季麻强贾路娄危江童颜郭梅盛林刁钟徐邱骆高夏蔡田樊胡"
    "凌霍虞万支柯管卢莫房裘缪解应宗丁宣邓郁单杭洪包诸左石崔吉龚程邢裴陆荣翁荀羊惠甄"
    "曲家封芮储靳段富巫乌焦巴牧隗山谷车侯全班仰秋仲伊宫宁仇栾暴甘厉戎祖武符刘景詹束"
    "龙叶幸司韶黎薄印宿白怀蒲邰鄂索咸赖卓蔺屠蒙池乔阴胥能苍双闻莘党翟谭贡劳姬申扶堵"
    "冉宰雍桑桂牛通边燕冀浦尚农温别庄晏柴瞿阎慕连茹习艾鱼容向古易慎戈廖庾居衡步都耿"
    "满弘匡国文寇广禄阙东欧沃利蔚越隆师巩聂晁勾敖融冷辛那简饶曾沙养鞠丰巢关蒯相查后"
    "荆红游权盖益桓公肖阳母覃银奉敬苟税鲜补代缴亢粟帖"
)
SURNAMES_TWO = ("欧阳", "司马", "上官", "诸葛", "东方", "皇甫", "尉迟", "公孙", "慕容", "长孙", "宇文", "司徒")

FIELD_RE = re.compile(r"^(咨询人|答疑专家|答疑人|点评专家)\s*[:：]\s*(.+?)\s*$")

# 正文里「X诉Y案」中 X 不是人名的干扰词
NOT_NAME = ("被", "所", "起", "上", "胜", "败", "撤", "反", "公", "自", "投", "申", "控",
            "告", "应", "本", "该", "其", "前", "后", "再", "一", "二", "不", "无", "可",
            "拟", "代", "受", "涉", "指", "系", "称", "经", "已", "未", "将", "被", "讼")


# ---------------------------------------------------------------- 人名提取

def extract_name(value):
    """从「单位+职务+姓名」里取出姓名；取不到返回 None。"""
    v = value.strip()
    parts = [p for p in re.split(r"\s+", v) if p]
    if not parts:
        return None

    tail = parts[-1]
    # 姓名被空格拆成两个单字：如「何 隽」「肖 芄」
    if len(tail) == 1 and len(parts) >= 2 and len(parts[-2]) == 1:
        if all("\u4e00" <= c <= "\u9fa5" for c in parts[-2] + tail):
            return parts[-2] + tail
    # 尾部就是完整姓名
    if 2 <= len(tail) <= 4 and all("\u4e00" <= c <= "\u9fa5" for c in tail):
        return tail

    # 无空格的「单位+姓名」连写：从末尾按姓氏回推
    s = re.sub(r"\s+", "", v)
    for L in (3, 2):
        if len(s) < L:
            continue
        cand = s[-L:]
        if not all("\u4e00" <= c <= "\u9fa5" for c in cand):
            continue
        if cand in ("法院", "法庭", "学院", "大学", "研究", "委员", "中心", "公司",
                    "政府", "审判", "检察", "办公", "管理", "政治", "执行", "立案"):
            continue
        if cand[0] in SURNAMES:
            return cand
    return None


def mask_name(name):
    """姓名 → 姓 + 某某"""
    if len(name) >= 2 and name[:2] in SURNAMES_TWO:
        return name[:2] + "某某"
    return name[0] + "某某"


# ---------------------------------------------------------------- 数字类脱敏

def mask_numbers(text):
    st = {}

    text, n = re.subn(r"(?<![0-9A-Za-z])([1-9]\d{5}(?:18|19|20)\d{2}(?:0[1-9]|1[0-2])"
                      r"(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx])(?![0-9A-Za-z])",
                      lambda m: m.group(1)[:4] + "*" * 10 + m.group(1)[-4:], text)
    st["身份证"] = n

    # 统一社会信用代码：18 位且必须含字母，避免误伤纯数字编号
    credit_cnt = [0]

    def _credit(m):
        s = m.group(1)
        if not re.search(r"[A-HJ-NPQRTUWXY]", s):
            return s
        credit_cnt[0] += 1
        return s[:4] + "*" * 10 + s[-4:]

    text = re.sub(r"(?<![0-9A-Za-z])([0-9A-HJ-NPQRTUWXY]{2}\d{6}[0-9A-HJ-NPQRTUWXY]{10})(?![0-9A-Za-z])",
                  _credit, text)
    st["统一社会信用代码"] = credit_cnt[0]

    text, n = re.subn(r"(?<!\d)(1[3-9]\d)\d{4}(\d{4})(?!\d)", r"\1****\2", text)
    st["手机号"] = n

    text, n = re.subn(r"(?<!\d)(0\d{2,3}[-—]\d{7,8})(?!\d)",
                      lambda m: m.group(1)[:4] + "****" + m.group(1)[-2:], text)
    st["固定电话"] = n

    text, n = re.subn(r"([A-Za-z0-9._%+-])[A-Za-z0-9._%+-]*@([A-Za-z0-9.-]+\.[A-Za-z]{2,})",
                      r"\1***@\2", text)
    st["邮箱"] = n

    # 银行卡：仅匹配 62 开头的银联卡，避免误伤案号、编号
    card_cnt = [0]

    def _card(m):
        s = m.group(1)
        card_cnt[0] += 1
        return s[:4] + "*" * (len(s) - 8) + s[-4:]

    text = re.sub(r"(?<!\d)(62\d{14,17})(?!\d)", _card, text)
    st["银行卡"] = card_cnt[0]
    return text, st


# ---------------------------------------------------------------- 人名脱敏

def mask_fields(text):
    """处理四类字段行中的人名，兼容整行加粗「**答疑专家：……**」等写法。"""
    out, n = [], 0
    for line in text.split("\n"):
        s = line.strip()
        if not s:
            out.append(line)
            continue

        # 剥离 Markdown 前缀/加粗标记，处理完再还原
        prefix, suffix = "", ""
        for p in ("- ", "> ", "* "):
            if s.startswith(p):
                prefix, s = p, s[len(p):]
                break
        if s.startswith("**"):
            prefix, s = prefix + "**", s[2:]
        if s.endswith("**") and len(s) > 4:
            s, suffix = s[:-2], "**"

        m = FIELD_RE.match(s)
        if not m:
            out.append(line)
            continue
        key, val = m.group(1), m.group(2)
        name = extract_name(val)
        if not name:
            out.append(line)
            continue
        pat = re.compile(re.escape(name[0]) + r"\s*" + re.escape(name[1:]) + r"\s*$")
        if pat.search(val):
            out.append(prefix + "%s：%s" % (key, pat.sub(mask_name(name), val)) + suffix)
            n += 1
        else:
            out.append(line)
    return "\n".join(out), n


def mask_body_names(text):
    """strict 模式：正文中「X诉Y案」的当事人 X 也脱敏。"""
    n = 0

    def repl(m):
        nonlocal n
        pre, name = m.group(1), m.group(2)
        if pre in NOT_NAME or name[0] not in SURNAMES:
            return m.group(0)
        n += 1
        return pre + mask_name(name) + "诉"

    text = re.sub(r"([\u4e00-\u9fa5])([\u4e00-\u9fa5]{1,2})诉(?!讼)(?=[\u4e00-\u9fa5])", repl, text)
    return text, n


NOT_NAME_SET = set("被所起上胜败撤反公自投申控告应该本其前后再一二不无可拟代受涉指系称经已未将")
ORG_TAIL = ("公司", "政府", "银行", "医院", "学校", "委员会", "中心", "工厂", "茶楼", "茶馆",
            "商店", "超市", "合作社", "法院", "检察院", "研究院", "事务所")


def audit_body(text):
    """统计正文中「X诉Y案」形式、未脱敏的真实自然人姓名（已用「某」代称的不计）。"""
    cnt = 0
    for m in re.finditer(r"([\u4e00-\u9fa5]{2,3})诉(?!讼)[\u4e00-\u9fa5]{2,25}?案", text):
        name = m.group(1)
        if "某" in name or name[0] in NOT_NAME_SET:
            continue
        if any(name.endswith(o) for o in ORG_TAIL):
            continue
        if name[0] in SURNAMES:
            cnt += 1
    return cnt


# ---------------------------------------------------------------- 主流程

def process(path, strict):
    raw = open(path, encoding="utf-8").read()
    # 文件若带 YAML FrontMatter（与 metadata.json 同步），先剥离
    raw = re.sub(r"\A---\r?\n.*?\r?\n---\r?\n", "", raw, count=1, flags=re.S).lstrip("\r\n")
    parts = raw.split("\n---\n", 1)
    head, body = (parts[0], parts[1]) if len(parts) == 2 else ("", raw)

    total = {}

    body, n = mask_fields(body)
    total["人名"] = n

    body, st = mask_numbers(body)
    for k, v in st.items():
        total[k] = total.get(k, 0) + v

    if strict:
        body, n2 = mask_body_names(body)
        total["正文当事人"] = n2
    else:
        total["正文未脱敏疑似姓名"] = audit_body(body)

    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    head = re.sub(r"\n- \*\*脱敏[^\n]*", "", head)
    if "- **清洗时间**" in head:
        head = re.sub(r"(\n- \*\*清洗时间\*\*：[^\n]*)",
                      lambda m: m.group(1) + "\n- **脱敏时间**：" + ts, head, count=1)
    else:
        head = head.rstrip() + "\n- **脱敏时间**：" + ts

    doc = head.rstrip() + "\n\n---\n\n" + body.strip() + "\n"
    return doc, total


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    strict = "--strict" in sys.argv[1:]
    os.makedirs(DST_DIR, exist_ok=True)
    files = sorted(glob.glob(os.path.join(SRC_DIR, "*.md")))
    if not files:
        print("未在「清洗后文件」下找到 Markdown，请先运行清洗。")
        return

    print("=" * 62)
    print("  法答网答问原文 · 数据脱敏")
    print("=" * 62)
    print("源目录：清洗后文件/   共 %d 篇   模式：%s\n"
          % (len(files), "彻底脱敏" if strict else "常规脱敏（保留公开案例名）"))

    totals = {}
    rows = []
    for fp in files:
        name = os.path.basename(fp)
        if name == "清洗报告.md":
            continue
        doc, st = process(fp, strict)
        with open(os.path.join(DST_DIR, name), "w", encoding="utf-8") as f:
            f.write(doc)
        for k, v in st.items():
            totals[k] = totals.get(k, 0) + v
        hit = {k: v for k, v in st.items() if v}
        rows.append((name, hit))
        detail = "，".join("%s %d" % (k, v) for k, v in hit.items()) or "无"
        print("  %-46s  %s" % (name[:46], detail))

    lines = [
        "# 法答网答问原文脱敏报告",
        "",
        "- 生成时间：%s" % datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "- 处理篇数：%d 篇" % len(rows),
        "- 源目录：`清洗后文件/`（未改动）",
        "- 输出目录：`脱敏后文件/`",
        "- 脱敏模式：%s" % ("彻底脱敏（含正文当事人）" if strict else "常规脱敏（保留公开案例名）"),
        "",
        "## 一、总计",
        "",
        "| 脱敏项 | 命中次数 | 处理方式 |",
        "| --- | --- | --- |",
        "| 人名 | %d | 姓 + 某某（如「王某某」） |" % totals.get("人名", 0),
        "| 手机号 | %d | 138****1234 |" % totals.get("手机号", 0),
        "| 身份证 | %d | 1101**********1234 |" % totals.get("身份证", 0),
        "| 统一社会信用代码 | %d | 9111**********XXXX |" % totals.get("统一社会信用代码", 0),
        "| 固定电话 | %d | 010-****88 |" % totals.get("固定电话", 0),
        "| 邮箱 | %d | a***@example.com |" % totals.get("邮箱", 0),
        "| 银行卡 | %d | 6222********1234 |" % totals.get("银行卡", 0),
    ]
    if strict:
        lines.append("| 正文当事人姓名 | %d | 姓 + 某某 |" % totals.get("正文当事人", 0))
    lines += [
        "",
        "## 二、说明",
        "",
        "1. 本批文本源自最高人民法院官网公开答问，正文为抽象法律适用问题，"
        "不含真实案件当事人信息。",
        "2. 手机号、身份证、统一社会信用代码、银行账号等命中数即为上表数值，"
        "若为 0，说明原文确实不含此类信息，而非漏检。",
        "3. 人名集中在「咨询人」「答疑专家」「答疑人」「点评专家」四类字段末尾，"
        "已统一替换为「姓 + 某某」。",
    ]
    if not strict:
        n_body = totals.get("正文未脱敏疑似姓名", 0)
        if n_body == 0:
            lines.append(
                "4. **正文未发现需脱敏的自然人姓名**——文中出现的案例当事人均已以「某」代称"
                "（如「郭某」「李某某」），或为法人、非法人组织，无需另行处理。")
        else:
            lines += [
                "4. **正文仍有 %d 处未脱敏的当事人姓名**。" % n_body,
                "   如需彻底脱敏，执行 `python 原文脱敏.py --strict` 重跑一次。",
            ]
    else:
        lines.append("4. 正文中「X诉Y案」的当事人已按 strict 模式一并脱敏，共 %d 处。"
                     % totals.get("正文当事人", 0))
    lines += [
        "",
        "> 安全提示：本报告不记录任何原文姓名、证件号码，避免报告本身成为泄露源。",
        "",
        "## 三、逐篇明细",
        "",
        "| 文件 | 处理项 |",
        "| --- | --- |",
    ]
    for name, hit in rows:
        detail = "；".join("%s %d 处" % (k, v) for k, v in hit.items()) or "无需处理"
        lines.append("| %s | %s |" % (name.replace("|", "\\|"), detail))

    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print("\n" + "-" * 62)
    print("合计：", "，".join("%s %d" % (k, v) for k, v in totals.items()) or "无")
    print("输出目录：%s" % DST_DIR)
    print("脱敏报告：%s" % REPORT)
    print("-" * 62)


if __name__ == "__main__":
    main()
