# 把本项目导入 GitHub · 手动操作指引

适用环境：Windows + Git 2.55（本机已装）。全程约 15 分钟，只需做一次；此后日常更新三条命令。

---

## 〇、先定一件事：仓库公开还是私有

| 选择 | 适用情形 | 注意 |
| --- | --- | --- |
| **Private（私有）** | 自用、所内共享、后续要接商业产品 | 免费账号也可建，协作者需逐个邀请 |
| **Public（公开）** | 作为作品集、供同行取用 | 任何人都能下载 |

本项目语料全部来自最高人民法院官网公开页面，**内容本身不涉密**。但正文著作权属原发布方，公开仓库请保留 `README.md` 第八节的使用声明，注明来源与「仅供学习研究」。若打算用于商业产品或对外服务，建议先设为 **Private**。

下文以仓库名 `fadawang-qa` 为例。GitHub 虽允许中文仓库名，但 URL 会被百分号编码，建议用 ASCII。

---

## 一、环境检查（本机现状）

```bash
git --version
```

已确认：`git version 2.55.0.windows.3`，可直接用。

但本机**尚未配置提交者身份**（`user.name` 与 `user.email` 均为空），不配的话第一次提交会直接报错 `Please tell me who you are`。所以从第二步开始。

---

## 二、配置 Git 身份（一次，永久生效）

在 Git Bash 或 PowerShell 中执行，把名字与邮箱换成你自己的：

```bash
git config --global user.name "wangxusong"
git config --global user.email "你的GitHub注册邮箱"
```

隐私建议：若不想公开真实邮箱，用 GitHub 提供的匿名地址，形如 `12345678+wangxusong@users.noreply.github.com`（数字是你的用户 ID，可在 GitHub → Settings → Emails 页面看到）。用这个地址提交，仓库里不会暴露真实邮箱。

验证：

```bash
git config --global --list
```

能看到 `user.name` 与 `user.email` 两行即成功。

---

## 三、在 GitHub 网页建一个**空**仓库

1. 登录 GitHub，点右上角 `+` → **New repository**；
2. **Repository name** 填 `fadawang-qa`；
3. 选 **Private** 或 **Public**（见第〇节）；
4. **下面三个勾选项全部不要勾**——`Add a README file`、`Add .gitignore`、`Choose a license`。

> 这一步是新手最容易踩的坑：勾了任何一项，远端就会先有一个提交，本地推送时会被拒绝（`Updates were rejected`）。我们要的是完全空的仓库。

5. 点 **Create repository**，页面会显示仓库地址，复制 HTTPS 那一行：

```
https://github.com/你的用户名/fadawang-qa.git
```

---

## 四、生成访问令牌（PAT）

GitHub 自 2021 年 8 月起**不再接受账号密码**推送，必须用令牌代替密码。

1. 右上角头像 → **Settings**；
2. 左侧拉到最底 → **Developer settings**；
3. **Personal access tokens** → **Tokens (classic)** → 右上 **Generate new token** → **Generate new token (classic)**；
4. **Note** 填 `fadawang-qa 推送`；**Expiration** 选 90 天（到期再续，比永久的安全）；
5. 勾选权限：**只需勾 `repo`**（整块），其余不勾；
6. 拉到底点 **Generate token**，页面显示一串 `ghp_` 开头的字符——**只显示这一次**，立刻复制到记事本保存。

> 令牌等同密码，不要写进代码、不要提交到仓库、不要发在群里。丢了就重新生成一个，旧的删掉即可。

---

## 五、本地初始化并推送（核心四步）

打开 Git Bash，进入项目目录后依次执行：

```bash
cd /d/脚本汇总/法答网问答

git init -b main
git add .
git status
```

`git status` 会列出待提交文件。**此时应看到 132 个文件**（见第九节清单），且 `日志/` 不在其中——`日志/` 已被 `.gitignore` 排除。确认无误后继续：

```bash
git commit -m "init: 法答网精选答问采集工具与 38 篇语料"
git remote add origin https://github.com/你的用户名/fadawang-qa.git
git push -u origin main
```

推送时会要求认证：

- **Username**：填 GitHub 用户名（不是邮箱）；
- **Password**：粘贴第四步的 `ghp_...` 令牌（粘贴时屏幕不显示字符，属正常，直接回车）。

若弹出 GitHub 登录窗口，也可选 `Sign in with your browser` 走浏览器授权，效果相同。

看到 `branch 'main' set up to track 'origin/main'` 即成功。

**验证**：刷新仓库网页，应显示 132 个文件、`README.md` 已自动渲染在首页、中文文件名正常显示。

---

## 六、备选路径：完全不碰命令行的网页上传

如果只想快速备份一次、不想装配置，可以用网页拖拽：

1. 建仓库时**要勾选** `Add a README file`（这样才有上传入口）；
2. 进入仓库 → **Add file** → **Upload files**；
3. 把文件／文件夹直接拖进浏览器窗口 → 填提交说明 → **Commit changes**。

三个必须知道的限制：

| 限制 | 影响 |
| --- | --- |
| 单次最多 100 个文件 | 本项目 132 个文件，需分 2～3 批传 |
| 单文件不超过 25MB | 本项目最大文件 436KB，无压力 |
| 拖拽文件夹时保留目录结构 | 需分批：先传根目录文件，再分别传 `答问原文/`、`清洗后文件/`、`脱敏后文件/` |

**缺点**：日后每批新增篇目都要重复拖拽，且无法自动判断哪些是新文件。**一次性交付可用，长期维护仍建议走命令行。**

---

## 七、日后更新：三条命令

```bash
cd /d/脚本汇总/法答网问答
git add -A
git commit -m "更新：新增第X批答问"
git push
```

先看 `git status` 再提交是好习惯，能避免把临时文件带进去。

---

## 八、常见报错速查

| 报错 | 原因 | 解决 |
| --- | --- | --- |
| `Please tell me who you are` | 未配身份 | 回到第二节配置 `user.name`／`user.email` |
| `fatal: not a git repository` | 当前目录不对 | `cd` 到项目目录再执行 |
| `remote origin already exists` | 已添加过远端 | `git remote set-url origin 新地址` |
| `Updates were rejected ... fetch first` | 建仓时勾了 README，远端已有提交 | `git pull --rebase origin main` 后重新 `git push` |
| `Authentication failed` | 用了账号密码，或令牌过期／权限不足 | 重新生成令牌，确认勾了 `repo` |
| 中文文件名显示成 `\346\263\225...` | Git 默认转义非 ASCII 文件名 | `git config --global core.quotepath false` |
| `warning: LF will be replaced by CRLF` | 换行符自动转换 | 已由 `.gitattributes` 处理；如仍出现可忽略 |
| 从仓库下载后 `.bat` 双击乱码或闪退 | 换行符被改成 LF、编码被转 | `.gitattributes` 已用 `*.bat -text` 锁定，勿删该文件 |

---

## 九、入库内容清单（132 个文件，约 2.2MB）

| 位置 | 数量 | 说明 |
| --- | --- | --- |
| 根目录 | 16 | README、使用说明、导入指引、3 个 `.py`、3 个 `.bat`、索引 md/csv、全集、`metadata.json`、`state.json`、`.gitignore`、`.gitattributes` |
| `答问原文/` | 38 | 带 YAML FrontMatter 的原文 |
| `清洗后文件/` | 39 | 38 篇 + 清洗报告 |
| `脱敏后文件/` | 39 | 38 篇 + 脱敏报告 |
| `日志/` | 0 | 已由 `.gitignore` 排除，不入库 |

另有两个隐藏配置文件**必须一起提交**，否则他人下载后 `.bat` 可能失效、日志会被误传：

- `.gitignore` —— 排除日志与缓存；
- `.gitattributes` —— 锁定 `*.bat` 为原样保存（GBK + CRLF），其余文本统一 LF。

---

## 十、可选：用 GitHub Desktop 代替命令行

不想记命令的话，装 **GitHub Desktop**（desktop.github.com）后：

1. 登录账号 → `File` → `Add local repository` → 选中本项目文件夹；
2. 界面提示 `create a repository` 时点确认，即完成初始化；
3. 左下角填提交说明 → **Commit to main** → 右上 **Publish repository**（可勾 `Keep this code private` 设为私有）。

此后每次更新，只需在界面里 `Fetch origin` → 写说明 → 提交 → `Push origin`，比命令行直观，且认证由客户端接管，不必手工管理令牌。

---

## 附：一次完整的命令流水（可整体复制）

```bash
cd /d/脚本汇总/法答网问答

# 1. 身份（只需一次）
git config --global user.name "wangxusong"
git config --global user.email "你的邮箱"

# 2. 初始化并提交
git init -b main
git add .
git status                 # 确认 132 个文件，日志不在其中

# 3. 提交并推送
git commit -m "init: 法答网精选答问采集工具与 38 篇语料"
git remote add origin https://github.com/你的用户名/fadawang-qa.git
git push -u origin main
```

推送完成后，建议在仓库 **Settings → General → Social preview** 上传一张封面图，并在 **About** 里填一句简介（例如「最高法法答网精选答问的采集、清洗、脱敏与元数据工具」），仓库看起来会完整很多。
