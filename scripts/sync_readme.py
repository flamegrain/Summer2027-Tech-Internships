#!/usr/bin/env python3
"""
Daily Markdown feed generator for flamegrain/Summer2027-Tech-Internships.
Pulls live verified internship data from the public InternPing API
(https://internping.com/api/*) using pure Python stdlib — zero dependencies.
"""

import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, List

API_BASE = "https://internping.com/api"
SITE_URL = "https://internping.com"
UA = "InternPing-Public-Feed-Bot/1.0 (+https://github.com/flamegrain/Summer2027-Tech-Internships)"

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LISTS_DIR = os.path.join(ROOT_DIR, "lists")

CAT_LABELS_EN = {
    "software_engineering": "Software Engineering",
    "ai_ml": "AI / Machine Learning",
    "data_science": "Data Science & Analytics",
    "quant_finance": "Quant & Fintech",
    "hardware_systems": "Hardware & Embedded",
    "security": "Cybersecurity",
    "product_design": "Product & Design",
    "research": "Research & Applied Science",
}

CAT_LABELS_ZH = {
    "software_engineering": "软件工程 (SWE)",
    "ai_ml": "AI / 机器学习",
    "data_science": "数据科学 / 分析",
    "quant_finance": "量化与金融科技",
    "hardware_systems": "硬件与嵌入式",
    "security": "网络安全",
    "product_design": "产品与设计",
    "research": "前沿科研 / PhD",
}


def fetch_json(path: str, params: Dict[str, Any] | None = None) -> Dict[str, Any]:
    url = f"{API_BASE}{path}"
    if params:
        qs = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None and v != ""})
        if qs:
            url = f"{url}?{qs}"
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def utm_url(path: str, medium: str = "readme", content: str = "", lang: str = "en") -> str:
    base = f"{SITE_URL}{path}"
    params = {
        "utm_source": "github",
        "utm_medium": medium,
        "utm_campaign": "summer2027",
    }
    if content:
        params["utm_content"] = content
    if lang == "zh":
        params["lang"] = "zh"
    sep = "&" if "?" in base else "?"
    return f"{base}{sep}{urllib.parse.urlencode(params)}"


def md_esc(text: Any, max_len: int = 120) -> str:
    s = str(text or "").replace("\r", " ").replace("\n", " ").replace("|", "\\|").strip()
    s = " ".join(s.split())
    if len(s) > max_len:
        s = s[: max_len - 1].rstrip() + "…"
    return s


def fmt_date(job: Dict[str, Any]) -> str:
    raw = str(job.get("posted_at") or job.get("first_seen_at") or "")
    return raw[:10] if len(raw) >= 10 else "—"


def fmt_visa(job: Dict[str, Any], lang: str = "en") -> str:
    is_zh = lang == "zh"
    vs = str(job.get("visa_status") or "not_specified")
    h1b_tier = job.get("h1b_tier") or (job.get("company_h1b_history") or {}).get("tier")
    parts = []
    if vs == "sponsorship_explicitly_supported":
        parts.append("✅ 支持赞助" if is_zh else "✅ Sponsor OK")
    elif vs == "explicitly_restricted":
        parts.append("🔒 限美籍" if is_zh else "🔒 Citizen/PR")
    else:
        parts.append("JD未注明" if is_zh else "Unstated")

    if h1b_tier == "high_volume":
        parts.append("H-1B高频" if is_zh else "H-1B High")
    elif h1b_tier == "active":
        parts.append("H-1B活跃" if is_zh else "H-1B Active")
    return " · ".join(parts)


def fmt_salary(job: Dict[str, Any], lang: str = "en") -> str:
    sal = str(job.get("salary") or "").strip()
    if not sal:
        return "—"
    if lang == "zh":
        sal = sal.replace("/hr", "/时").replace("/mo", "/月").replace("/yr", "/年")
    return md_esc(sal, 32)


def render_jobs_table(jobs: List[Dict[str, Any]], lang: str = "en", medium: str = "readme") -> str:
    is_zh = lang == "zh"
    header = (
        "| 公司 | 岗位名称 | 地点 | 披露薪资 | 签证 / H-1B | 收录日期 | 官方直投 |\n"
        "| :--- | :--- | :--- | :--- | :--- | :--- | :---: |"
        if is_zh
        else "| Company | Role | Location | Disclosed Pay | Visa (JD) · H-1B | Date | Apply |\n"
        "| :--- | :--- | :--- | :--- | :--- | :--- | :---: |"
    )
    rows = [header]
    for job in jobs:
        comp_raw = str(job.get("company") or "")
        comp_slug_q = urllib.parse.quote(comp_raw)
        comp_link = utm_url(f"/?company={comp_slug_q}", medium=medium, content="company_cell", lang=lang)
        comp_md = f"[**{md_esc(comp_raw, 40)}**]({comp_link})"

        role_raw = (job.get("role_zh") or job.get("role")) if is_zh else job.get("role")
        job_id = job.get("id")
        role_detail = utm_url(f"/jobs/{job_id}", medium=medium, content="job_detail", lang=lang) if job_id else job.get("url", SITE_URL)
        role_md = f"[{md_esc(role_raw, 72)}]({role_detail})"

        loc_raw = (job.get("location_zh") or job.get("location")) if is_zh else job.get("location")
        loc_md = md_esc(str(loc_raw or "").split(";")[0], 34)

        sal_md = fmt_salary(job, lang=lang)
        visa_md = fmt_visa(job, lang=lang)
        date_md = fmt_date(job)
        apply_url = str(job.get("url") or role_detail).strip()
        apply_md = f"[{'直投 ↗' if is_zh else 'Apply ↗'}]({apply_url})"

        rows.append(f"| {comp_md} | {role_md} | {loc_md} | {sal_md} | {visa_md} | `{date_md}` | {apply_md} |")
    return "\n".join(rows)


def render_pay_benchmarks(insights: Dict[str, Any], lang: str = "en") -> str:
    is_zh = lang == "zh"
    by_cat = insights.get("compensation_by_category") or {}
    if not by_cat:
        return ""
    labels = CAT_LABELS_ZH if is_zh else CAT_LABELS_EN
    lines = [
        "| 岗位方向 | 披露样本数 | P25 – P75 时薪区间 | 中位时薪 |"
        if is_zh
        else "| Track | Disclosed Roles | P25 – P75 Range | Median Pay |",
        "| :--- | :---: | :---: | :---: |",
    ]
    for cat, st in list(by_cat.items())[:6]:
        name = labels.get(cat, cat)
        cnt = st.get("count", 0)
        p25 = st.get("p25_hourly", 0)
        p75 = st.get("p75_hourly", 0)
        med = st.get("median_hourly", 0)
        unit = "/时" if is_zh else "/hr"
        lines.append(f"| {name} | {cnt} | `${p25} – ${p75}{unit}` | **`${med}{unit}`** |")
    return "\n".join(lines)


def build_readme_en(stats: Dict[str, Any], insights: Dict[str, Any], latest_jobs: List[Dict[str, Any]], updated_utc: str) -> str:
    total = int(stats.get("total_internships") or 0)
    companies = int(stats.get("companies_count") or 500)
    median_hr = (insights.get("compensation_overall") or {}).get("median_hourly", 46)
    disclosed_n = (insights.get("compensation_overall") or {}).get("count", 250)
    active_h1b = (insights.get("visa_and_h1b_landscape") or {}).get("total_active_h1b_company_postings", 800)
    new_7d = (insights.get("freshness") or {}).get("last_7d", 0)

    home_link = utm_url("/", "readme", "hero_cta")
    pricing_link = utm_url("/pricing", "readme", "pro_cta")
    digest_link = utm_url("/digest/latest", "readme", "digest_cta")
    account_link = utm_url("/account", "readme", "account_cta")

    table_md = render_jobs_table(latest_jobs, lang="en", medium="readme")
    pay_md = render_pay_benchmarks(insights, lang="en")

    return f"""# 📡 Summer 2027 & 2026 Tech, AI & Quant Internships (North America)

<p align="center">
  <a href="{home_link}"><img src="https://img.shields.io/badge/Live%20Verified%20Roles-{total:,}-C2410C?style=for-the-badge" alt="Live Verified Roles"></a>
  <a href="{home_link}"><img src="https://img.shields.io/badge/Median%20Pay-%24{median_hr}%2Fhr-1C1917?style=for-the-badge" alt="Median Hourly Pay"></a>
  <a href="{home_link}"><img src="https://img.shields.io/badge/Active%20H--1B%20Sponsors-{active_h1b:,}-15803D?style=for-the-badge" alt="Active H-1B Sponsors"></a>
  <a href="{digest_link}"><img src="https://img.shields.io/badge/Updated-Daily%20UTC-57534E?style=for-the-badge" alt="Updated Daily"></a>
</p>

<p align="center">
  <b>English</b> · <a href="./README.zh-CN.md">简体中文版（北美留学生实习清单）</a> · <a href="{home_link}"><b>Open Interactive Live Radar ({total:,}+ Roles) →</b></a> · <a href="{pricing_link}"><b>Instant Discord/Email Alerts (Pro)</b></a>
</p>

> **Zero ads. Zero login walls. Zero ghost links.** Every listing below is synced daily from official company career portals & public ATS feeds (Workday, Greenhouse, Lever, Ashby, SmartRecruiters), audited for dead links, and enriched with **disclosed hourly pay**, **verbatim JD work-authorization quotes**, and **separate USCIS FY2020–FY2025 H-1B employer history** by **[InternPing]({home_link})**.

---

## ⚡ Why Students Bookmark This Repo + [InternPing.com]({home_link})

| Feature | This GitHub Repo (Daily Snapshot) | [InternPing Live Radar (Free)]({home_link}) | [InternPing Pro · Season Pass ($29 / 4mo)]({pricing_link}) |
| :--- | :---: | :---: | :---: |
| **Verified Active Openings** | Latest 60 + 5 Track Lists | **All {total:,}+ Roles ({companies}+ Companies)** | **All {total:,}+ Roles ({companies}+ Companies)** |
| **Multi-Filter Search (Pay, Metro, Skills, Degree)** | Static Markdown | ✅ Full Instant Filter | ✅ Full Filter + **5 Saved Radar Rules** |
| **Disclosed Pay + Verbatim F-1/Visa Evidence** | ✅ Included | ✅ Full Quotes + IQR Insights | ✅ Full Quotes + Watchlist Filters |
| **New-Opening Alert Speed** | Daily GitHub commit | Weekly Monday Digest & Public RSS | ⚡ **Instant Email + Personal Discord/Slack Webhook + Private RSS** |
| **Application Tracker (Saved/Applied/OA Deadlines)** | — | Local Browser Storage | ☁️ **Cross-Device Cloud Sync + 24h/72h OA Deadline Reminders** |

👉 **[Browse all {total:,}+ filterable internships free on InternPing →]({home_link})**  
⚡ **Want to apply within hours of a drop instead of days later?** Get the **1-time $29 Season Pass** (4 months, **zero auto-renewal**) in the **[InternPing Member Center]({account_link})**.

---

## 🧭 Curated Track Lists (Auto-Updated Daily)

- 🤖 **[AI / Machine Learning & Research Internships](./lists/ai-ml-internships.md)** — LLM, GenAI, CV, Robotics & PhD Labs
- 📈 **[Quant & Fintech Internships](./lists/quant-finance-internships.md)** — Trading, Quant Research, Quant Dev & Core Finance
- 🛂 **[F-1 Friendly & Active H-1B Sponsor Internships](./lists/f1-friendly-h1b-internships.md)** — Excludes U.S. Citizen / Clearance / ITAR locks
- 💰 **[Highest Disclosed Pay Internships ($/hr)](./lists/high-pay-internships.md)** — Ranked by real employer-disclosed hourly compensation
- 🇨🇦 **[Canada Tech & Co-op Internships](./lists/canada-coop-internships.md)** — Toronto, Waterloo, Vancouver & Montreal
- 📰 **[Public Weekly Top 20 Digest]({digest_link})** — Shareable weekly edition for school clubs & Discord servers

---

## 📊 Live Market Pulse (Updated `{updated_utc}`)

- **Active Verified Openings:** `{total:,}` across `{companies}+` North America employers (`+{new_7d}` new drops in the last 7 days)
- **Disclosed Hourly Pay:** Median **`${median_hr}/hr`** across `{disclosed_n}` roles with verified pay ranges
- **International Student Coverage:** `{active_h1b:,}` active openings at employers with active USCIS H-1B approval history

{pay_md}

---

## 🆕 Latest 60 Verified Internships (Auto-Synced Daily)

> Showing the **60 freshest openings** below. For all **{total:,}+ live roles**, metro filters, skill intersection (`Python + PyTorch`), and one-click CSV export, visit **[InternPing Live Radar →]({home_link})**.

{table_md}

---

## 🔌 Free 1-Click RSS Feeds for Your School Discord / Slack

Plug any live RSS 2.0 URL below into **MonitoRSS**, **FeedCord**, or Slack `/feed subscribe`:

- **All Verified Tech Internships:** `https://internping.com/api/rss`
- **F-1 Friendly US SWE:** `https://internping.com/api/rss?role_category=software_engineering&region=us&exclude_restricted=true&exclude_defense=true`
- **AI / ML ($50+/hr Disclosed):** `https://internping.com/api/rss?role_category=ai_ml&min_hourly=50`
- **Canada Tech & Co-op:** `https://internping.com/api/rss?region=canada`
- **PhD & Research Labs:** `https://internping.com/api/rss?degree_level=phd`

Need **custom company watchlists** (e.g. OpenAI, Anthropic, Stripe, Jane Street) or **instant personal Discord Webhook alerts**? Configure them in **[InternPing Pro]({pricing_link})**.

---

## 🤝 Community & Feedback

- Spot a closed link or missing employer? [Open an Issue](https://github.com/flamegrain/Summer2027-Tech-Internships/issues/new/choose) or report directly on any card at [internping.com]({home_link}).
- ⭐ **Star this repo** to support daily free updates for the 2026 & 2027 recruiting seasons!

<sub>Powered by <a href="{home_link}">InternPing · 实习雷达</a> · Operated by FLANEXUS TRADING LIMITED · Last synced: {updated_utc}</sub>
"""


def build_readme_zh(stats: Dict[str, Any], insights: Dict[str, Any], latest_jobs: List[Dict[str, Any]], updated_utc: str) -> str:
    total = int(stats.get("total_internships") or 0)
    companies = int(stats.get("companies_count") or 500)
    median_hr = (insights.get("compensation_overall") or {}).get("median_hourly", 46)
    disclosed_n = (insights.get("compensation_overall") or {}).get("count", 250)
    active_h1b = (insights.get("visa_and_h1b_landscape") or {}).get("total_active_h1b_company_postings", 800)
    new_7d = (insights.get("freshness") or {}).get("last_7d", 0)

    home_link = utm_url("/", "readme_zh", "hero_cta", lang="zh")
    pricing_link = utm_url("/pricing", "readme_zh", "pro_cta", lang="zh")
    digest_link = utm_url("/digest/latest", "readme_zh", "digest_cta", lang="zh")

    table_md = render_jobs_table(latest_jobs, lang="zh", medium="readme_zh")
    pay_md = render_pay_benchmarks(insights, lang="zh")

    return f"""# 📡 2027 / 2026 北美科技、AI 与量化实习实时清单（中文版）

<p align="center">
  <a href="{home_link}"><img src="https://img.shields.io/badge/在招核验岗位-{total:,}-C2410C?style=for-the-badge" alt="在招核验岗位"></a>
  <a href="{home_link}"><img src="https://img.shields.io/badge/中位披露时薪-%24{median_hr}%2F小时-1C1917?style=for-the-badge" alt="中位时薪"></a>
  <a href="{home_link}"><img src="https://img.shields.io/badge/活跃H--1B雇主岗位-{active_h1b:,}-15803D?style=for-the-badge" alt="H-1B雇主"></a>
</p>

<p align="center">
  <a href="./README.md">English Version</a> · <b>简体中文</b> · <a href="{home_link}"><b>打开完整双语实习雷达（{total:,}+ 岗）→</b></a> · <a href="{pricing_link}"><b>开通 $29 招聘季实时提醒</b></a>
</p>

> **零广告、零登录墙、零虚构数据。** 由 **[InternPing 实习雷达]({home_link})** 每日自动直连企业官方招聘系统（Workday / Greenhouse / Lever / Ashby / SmartRecruiters）核验存活，附带**官方披露时薪**、**JD 原文 F-1/CPT 签证证据**与独立的 **USCIS FY2020–FY2025 H-1B 历史参考**。

---

## 🧭 细分赛道每日榜单

- 🤖 **[AI / 机器学习与前沿科研实习](./lists/ai-ml-internships.md)**
- 📈 **[量化与金融科技 (Quant & Fintech) 实习](./lists/quant-finance-internships.md)**
- 🛂 **[北美 F-1 国际生友好 · 活跃 H-1B 雇主精选](./lists/f1-friendly-h1b-internships.md)**（已过滤限美籍与国防 ITAR 岗）
- 💰 **[高薪披露时薪榜 ($/hr 排序)](./lists/high-pay-internships.md)**
- 🇨🇦 **[加拿大科技与 Co-op 实习](./lists/canada-coop-internships.md)**
- 📰 **[每周一公开 Top 20 实习周报]({digest_link})**

---

## 📊 实时北美实习行情（更新于 `{updated_utc}`）

- **全库在招核验岗位：** `{total:,}` 岗，覆盖 `{companies}+` 家北美企业（近 7 天新上 `+{new_7d}` 岗）
- **官方披露薪资：** 整体中位时薪 **`${median_hr}/小时`**（共 `{disclosed_n}` 个明确披露薪资的岗位）
- **留学生友好度：** `{active_h1b:,}` 个在招岗位来自 USCIS 活跃 H-1B 赞助雇主

{pay_md}

---

## 🆕 最新 60 个已核验北美实习岗位

> 以下仅展示最新 60 个岗位。如需按**城市/都市圈、最低时薪（$50+/时）、技能交集（Python + PyTorch）、学历（本/硕/博）与一键 F-1 过滤**检索全部 **{total:,}+ 岗**，请访问 **[InternPing 实习雷达 →]({home_link})**。  
> ⚡ 需要**心仪名企 Watchlist 新岗秒推（邮件 + 私人 Discord Webhook + 云端 OA 截止提醒）**？可查看 **[招聘季通票（$29 / 4 个月一次性，不自动续费）→]({pricing_link})**。

{table_md}

---

## 🔌 社群免费中文 RSS 实时订阅

可直接复制以下链接接入学校 CSSA / CS 群的 Discord（MonitoRSS / FeedCord）或 Slack：

- **全量中文实习 RSS：** `https://internping.com/api/rss?lang=zh`
- **美国 F-1 友好 SWE：** `https://internping.com/api/rss?lang=zh&role_category=software_engineering&region=us&exclude_restricted=true&exclude_defense=true`
- **高薪 AI/ML ($50+/时)：** `https://internping.com/api/rss?lang=zh&role_category=ai_ml&min_hourly=50`
- **加拿大科技与 Co-op：** `https://internping.com/api/rss?lang=zh&region=canada`

---

⭐ **觉得有帮助欢迎点个 Star**，每天自动同步最新北美核验岗位！  
<sub>由 <a href="{home_link}">InternPing · 实习雷达</a> 每日自动更新 · 更新时间：{updated_utc}</sub>
"""


def build_track_page(
    title: str,
    subtitle: str,
    jobs: List[Dict[str, Any]],
    radar_path: str,
    updated_utc: str,
    total_all: int,
) -> str:
    radar_link = utm_url(radar_path, "track_list", "open_filter")
    pricing_link = utm_url("/pricing", "track_list", "pro_cta")
    table_md = render_jobs_table(jobs, lang="en", medium="track_list")
    return f"""# {title}

> {subtitle}  
> **Last synced:** `{updated_utc}` · Showing top **{len(jobs)}** verified roles · **[Explore all {total_all:,}+ live internships on InternPing →]({radar_link})**

⬅️ [Back to Main List (All Tracks)](../README.md) · [简体中文主榜](../README.zh-CN.md) · ⚡ [Get Instant Alerts ($29 Season Pass)]({pricing_link})

---

{table_md}

---

👉 Want instant Discord / Email alerts the moment new roles drop in this track? Set up a custom Radar rule at **[InternPing Pro →]({pricing_link})**.
"""


def main() -> int:
    os.makedirs(LISTS_DIR, exist_ok=True)
    updated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    stats = fetch_json("/stats")
    insights = fetch_json("/insights")
    total_all = int(stats.get("total_internships") or 0)

    latest_jobs = fetch_json("/internships", {"limit": 60, "sort": "latest"}).get("items") or []
    ai_jobs = fetch_json("/internships", {"role_category": "ai_ml", "limit": 60, "sort": "latest"}).get("items") or []
    quant_jobs = fetch_json("/internships", {"role_category": "quant_finance", "limit": 60, "sort": "latest"}).get("items") or []
    if len(quant_jobs) < 15:
        fin_jobs = fetch_json("/internships", {"company_type": "finance", "limit": 60, "sort": "latest"}).get("items") or []
        seen_ids = {j.get("id") for j in quant_jobs}
        quant_jobs.extend([j for j in fin_jobs if j.get("id") not in seen_ids])
        quant_jobs = quant_jobs[:60]

    f1_jobs = (
        fetch_json(
            "/internships",
            {
                "region": "us",
                "exclude_restricted": "true",
                "exclude_defense": "true",
                "h1b_history": "active_sponsor",
                "limit": 60,
                "sort": "latest",
            },
        ).get("items")
        or []
    )
    high_pay_jobs = fetch_json("/internships", {"high_salary": "true", "sort": "salary", "limit": 60}).get("items") or []
    canada_jobs = fetch_json("/internships", {"region": "canada", "limit": 60, "sort": "latest"}).get("items") or []

    files = {
        os.path.join(ROOT_DIR, "README.md"): build_readme_en(stats, insights, latest_jobs, updated_utc),
        os.path.join(ROOT_DIR, "README.zh-CN.md"): build_readme_zh(stats, insights, latest_jobs, updated_utc),
        os.path.join(LISTS_DIR, "ai-ml-internships.md"): build_track_page(
            "🤖 AI, Machine Learning & Research Internships (Summer 2027 / 2026)",
            "Verified ML, LLM, Generative AI, Computer Vision, NLP & Robotics internships sourced directly from official ATS portals.",
            ai_jobs,
            "/?cat=ai_ml",
            updated_utc,
            total_all,
        ),
        os.path.join(LISTS_DIR, "quant-finance-internships.md"): build_track_page(
            "📈 Quant Trading, Research & Fintech Internships (Summer 2027 / 2026)",
            "Verified Quantitative Trading, Quant Research, Quant Developer & Fintech engineering internships across North America.",
            quant_jobs,
            "/?cat=quant_finance",
            updated_utc,
            total_all,
        ),
        os.path.join(LISTS_DIR, "f1-friendly-h1b-internships.md"): build_track_page(
            "🛂 F-1 Friendly & Active H-1B Sponsor Internships (US)",
            "Excludes postings with U.S. Citizenship, Security Clearance, or Defense/ITAR restrictions — filtered to active USCIS H-1B sponsors.",
            f1_jobs,
            "/?region=us&no_citizen=1&no_defense=1&h1b=active_sponsor",
            updated_utc,
            total_all,
        ),
        os.path.join(LISTS_DIR, "high-pay-internships.md"): build_track_page(
            "💰 Highest Disclosed Pay Tech & Quant Internships ($/hr)",
            "Ranked strictly by verified employer-disclosed compensation from official job descriptions (zero estimates or crowdsourced guesses).",
            high_pay_jobs,
            "/?sal=1&sort=salary",
            updated_utc,
            total_all,
        ),
        os.path.join(LISTS_DIR, "canada-coop-internships.md"): build_track_page(
            "🇨🇦 Canada Tech & Co-op Internships (Summer 2027 / 2026)",
            "Verified software, AI, data & hardware internships across Toronto, Waterloo, Vancouver, Montreal & Remote Canada.",
            canada_jobs,
            "/?region=canada",
            updated_utc,
            total_all,
        ),
    }

    for path, content in files.items():
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"Wrote {os.path.relpath(path, ROOT_DIR)} ({len(content):,} bytes)")

    print(
        f"Synced successfully: total={total_all}, latest={len(latest_jobs)}, "
        f"ai={len(ai_jobs)}, quant={len(quant_jobs)}, f1={len(f1_jobs)}, pay={len(high_pay_jobs)}, ca={len(canada_jobs)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
