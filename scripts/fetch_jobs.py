#!/usr/bin/env python3
"""
Job Radar Remote - Fetcher & Deduplicator
Collecte les offres d'emploi en télétravail depuis des flux RSS et API publiques,
filtre par mots-clés sur 3 domaines, déduplique par empreinte SHA-256 (titre|lien),
et persiste les données dans data/latest.json et data/archive/YYYY-MM-DD.json.
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any

# Chemins du projet
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
ARCHIVE_DIR = DATA_DIR / "archive"
LATEST_FILE = DATA_DIR / "latest.json"

# Contraintes de rétention pour garder le dépôt léger
MAX_ARCHIVE_DAYS = 30
MAX_LATEST_JOBS = 300
MAX_DESCRIPTION_LEN = 260
REQUEST_TIMEOUT = 20

USER_AGENT = (
    "JobRadarRemote/1.0 (+https://github.com/job-radar-remote; Python-urllib)"
)

CATEGORIES: dict[str, dict[str, Any]] = {
    "instructional-design": {
        "label": "Instructional Design & E-learning",
        "keywords": [
            "instructional design",
            "instructional designer",
            "junior instructional designer",
            "learning designer",
            "learning experience designer",
            "lxd",
            "e-learning",
            "elearning",
            "learning experience",
            "curriculum designer",
            "curriculum developer",
            "pedagogical",
            "ingénieur pédagogique",
            "ingénieur technopédagogique",
            "concepteur pédagogique",
            "concepteur d'expériences d'apprentissage",
            "concepteur e-learning",
            "spécialiste en formation numérique",
            "digital learning specialist",
            "educational content developer",
            "online course developer",
            "learning architect",
            "educational technologist",
            "digital learning consultant",
            "edtech specialist",
            "ai instructional designer",
            "technical course creator",
            "articulate",
            "articulate 360",
            "storyline",
            "rise 360",
            "captivate",
            "scorm",
            "xapi",
            "lms",
            "moodle",
            "lms administrator",
            "lms specialist",
            "learning management system consultant",
            "learning & development",
            "l&d",
            "course creator",
            "course designer",
            "training specialist",
            "training content developer",
            "interactive learning developer",
            "multimedia learning developer",
            "digital learning content creator",
        ],
    },
    "vacation-teaching": {
        "label": "Vacation & Formation IA",
        "keywords": [
            "vacataire",
            "vacation",
            "recours aux vacataires",
            "appel à manifestation d'intérêt",
            "appel à candidatures",
            "enseignement à la vacation",
            "titulaire d'un master",
            "encadrement de tp",
            "semestre de printemps",
            "formateur",
            "formateur vacataire",
            "freelance trainer",
            "enseignant",
            "enseignant vacataire",
            "enseignant contractuel",
            "enseignant à temps partiel",
            "enseignant associé",
            "enseignant en ligne",
            "online lecturer",
            "professeur",
            "professeur vacataire",
            "ai trainer",
            "generative ai trainer",
            "generative ai instructor",
            "prompt engineering instructor",
            "ai tools trainer",
            "ai automation trainer",
            "ai educator",
            "technical ai trainer",
            "ml trainer",
            "education specialist",
            "instructor",
            "machine learning instructor",
            "python instructor",
            "python tutor",
            "python teacher",
            "python mentor",
            "data science instructor",
            "technical trainer",
            "mentor",
            "tutor",
            "lecturer",
            "adjunct lecturer",
            "adjunct professor",
            "adjunct faculty",
            "contract lecturer",
            "teaching assistant",
            "tutorial instructor",
            "laboratory instructor",
            "lab instructor",
            "visiting lecturer",
            "industry lecturer",
            "part-time lecturer",
            "phd teaching assistant",
            "associate lecturer",
            "chargé de cours",
            "chargé de travaux dirigés",
            "chargé de travaux pratiques",
            "intervenant universitaire",
            "intervenant professionnel",
            "doctorant vacataire",
            "adjunct",
            "bootcamp",
            "teaching",
            "ai task designer",
            "remote worldwide",
            "remote global",
            "work from anywhere",
            "fully remote",
            "remote emea",
            "remote mena",
            "remote africa",
            "remote morocco",
            "international contractor",
            "remote freelance",
            "part-time remote",
            "weekend instructor",
            "weekend classes",
            "french speaking remote",
            "arabic speaking remote",
            "informatique fondamentale",
            "algorithmique",
            "structures de données",
            "programmation orientée objet",
            "développement web",
            "bases de données",
            "intelligence artificielle",
            "deep learning",
            "big data",
            "analyse de données",
            "ia générative",
            "prompt engineering",
            "cloud computing",
            "internet des objets",
            "iot",
            "sciences de l'éducation",
            "didactique de l'informatique",
            "digital learning",
            "ia appliquée à l'éducation",
            "technologies éducatives",
            "compétences numériques",
        ],
    },
    "emploi-public-maroc": {
        "label": "Emploi Public (État — Maroc)",
        "keywords": [
            "python",
            "ia",
            "informatique",
            "technologies de l'information",
            "développement logiciel",
            "programmation",
            "data science",
            "intelligence artificielle",
            "machine learning",
            "deep learning",
            "data analyst",
            "ingénierie pédagogique",
            "technologies éducatives",
            "digital learning",
            "e-learning",
            "formateur",
            "enseignant",
            "professeur",
            "ofppt",
            "tic",
            "tice",
            "علوم المعلومات",
            "المعلوميات",
            "الإعلاميات",
            "الذكاء الاصطناعي",
            "علم البيانات",
            "البيانات",
            "التكوين المهني",
            "التكنولوجيا التربوية",
            "تكنولوجيا التربية",
        ],
    },
    "ai-data-edtech": {
        "label": "IA & Data / EdTech",
        "keywords": [
            "artificial intelligence",
            "ai instructor",
            "artificial intelligence instructor",
            "artificial intelligence teacher",
            "ai educator",
            "machine learning",
            "machine learning instructor",
            "deep learning",
            "deep learning instructor",
            "llm",
            "llm evaluator",
            "large language model",
            "generative ai",
            "generative ai trainer",
            "generative ai specialist",
            "genai",
            "nlp",
            "nlp instructor",
            "natural language processing",
            "computer vision",
            "computer vision instructor",
            "ai response evaluator",
            "ai model evaluator",
            "ai coding trainer",
            "prompt engineer",
            "prompt engineering",
            "junior ai engineer",
            "junior machine learning engineer",
            "ai research assistant",
            "educational ai researcher",
            "ai content specialist",
            "data scientist",
            "data science",
            "data science instructor",
            "data science mentor",
            "data engineer",
            "analytics engineer",
            "data analytics trainer",
            "mlops",
            "ai engineer",
            "ai mentor",
            "ai trainer",
            "ml trainer",
            "neural networks instructor",
            "edtech",
            "learning analytics",
            "adaptive learning",
            "intelligence artificielle",
            "pytorch",
            "tensorflow",
            "scikit-learn",
            "sklearn",
            "keras",
            "huggingface",
            "transformers",
            "langchain",
            "rag",
            "rlhf",
            "fine-tuning",
            "neural network",
            "ai task designer",
        ],
    },
    "python-web-dev": {
        "label": "Développement Python / Web",
        "keywords": [
            "python",
            "django",
            "fastapi",
            "flask",
            "full stack",
            "fullstack",
            "full-stack",
            "frontend",
            "front-end",
            "backend",
            "back-end",
            "web developer",
            "développeur web",
            "javascript",
            "typescript",
            "react",
            "vue.js",
            "vuejs",
            "next.js",
            "nextjs",
            "node.js",
            "nodejs",
            "svelte",
            "software engineer",
            "software developer",
        ],
    },
}

# Pré-compilation des motifs regex (bornes de mots pour les sigles courts)
_COMPILED_KEYWORDS: dict[str, list[tuple[str, re.Pattern[str]]]] = {}
for cat_id, cfg in CATEGORIES.items():
    patterns: list[tuple[str, re.Pattern[str]]] = []
    for kw in cfg["keywords"]:
        escaped = re.escape(kw)
        if len(kw) <= 4 and kw.isalnum():
            pat = re.compile(rf"\b{escaped}\b", re.IGNORECASE)
        else:
            pat = re.compile(rf"(?<!\w){escaped}(?!\w)", re.IGNORECASE)
        patterns.append((kw, pat))
    _COMPILED_KEYWORDS[cat_id] = patterns


def clean_html(raw: str | None) -> str:
    """Supprime les balises HTML et normalise les espaces."""
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def truncate_text(text: str, max_len: int = MAX_DESCRIPTION_LEN) -> str:
    """Tronque proprement un texte à max_len caractères."""
    if len(text) <= max_len:
        return text
    cut = text[: max_len - 1].rsplit(" ", 1)[0]
    return f"{cut}…"


def make_job_id(title: str, link: str) -> str:
    """Empreinte SHA-256 déterministe basée sur titre|lien."""
    payload = f"{title.strip()}|{link.strip()}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def parse_iso_date(raw_date: str | int | float | None, fallback_iso: str) -> str:
    """Normalise une date (ISO, RFC 2822 ou timestamp) en ISO 8601 UTC."""
    if raw_date is None or raw_date == "":
        return fallback_iso
    if isinstance(raw_date, (int, float)):
        dt = datetime.fromtimestamp(float(raw_date), tz=timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    s = str(raw_date).strip()
    if s.isdigit():
        dt = datetime.fromtimestamp(int(s), tz=timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        pass
    try:
        dt = parsedate_to_datetime(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError):
        return fallback_iso


def classify_job(
    title: str, description: str, tags: list[str]
) -> tuple[str | None, list[str]]:
    """
    Classe une offre dans l'un des 3 domaines cibles et retourne (category_id, matched_keywords).
    Le titre est déterminant : une offre ne doit pas être retenue uniquement
    parce qu'une description marketing mentionne un domaine. Le corps/tags
    peuvent soutenir une candidature seulement lorsque plusieurs termes
    ciblés sont présents.
    """
    body_text = f"{description} {' '.join(tags)}"
    best_cat: str | None = None
    best_score = 0
    best_matches: list[str] = []

    for cat_id in (
        "vacation-teaching",
        "emploi-public-maroc",
        "instructional-design",
        "ai-data-edtech",
        "python-web-dev",
    ):
        if cat_id == "vacation-teaching":
            role_pattern = re.compile(
                r"(?<!\w)(?:"
                r"instructor|trainer|tutor|teacher|lecturer|adjunct|mentor|"
                r"formateur|enseignant|professeur|vacataire|chargé de cours|"
                r"intervenant|animateur|facilitator|bootcamp|faculty"
                r")(?!\w)",
                re.IGNORECASE,
            )
            if not role_pattern.search(title):
                continue
        score = 0
        matches: list[str] = []
        for kw, pat in _COMPILED_KEYWORDS[cat_id]:
            in_title = bool(pat.search(title))
            in_body = bool(pat.search(body_text))
            if in_title:
                score += 10
                matches.append(kw)
            elif in_body:
                # Les occurrences dans le corps ne servent qu'à départager
                # une offre déjà soutenue par plusieurs termes ciblés.
                score += 1
                matches.append(kw)
        title_matches = sum(
            1 for kw, pat in _COMPILED_KEYWORDS[cat_id]
            if pat.search(title)
        )
        body_matches = sum(
            1 for kw, pat in _COMPILED_KEYWORDS[cat_id]
            if pat.search(body_text)
        )
        if title_matches == 0 and body_matches < 3:
            continue
        if score > best_score:
            best_score = score
            best_cat = cat_id
            best_matches = matches[:6]

    return best_cat, best_matches


def is_target_public_offer(title: str) -> bool:
    """Limite les emplois publics aux domaines recherchés dans le profil."""
    domain_pattern = re.compile(
        r"(?<!\w)(?:"
        r"python|ia|informatique|computer science|data science|data analyst|"
        r"intelligence artificielle|machine learning|deep learning|"
        r"ingénierie pédagogique|technologies éducatives|"
        r"digital learning|e-learning|elearning|tic|tice|"
        r"الذكاء الاصطناعي|المعلوميات|الإعلاميات|علوم المعلومات|"
        r"علم البيانات|البيانات|التكنولوجيا التربوية|تكنولوجيا التربية"
        r")(?!\w)",
        re.IGNORECASE,
    )
    return bool(domain_pattern.search(title))


def http_get_bytes(url: str) -> bytes:
    """Effectue une requête HTTP GET avec User-Agent et timeout."""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json, application/rss+xml, application/xml, text/xml, */*",
        },
    )
    with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
        return resp.read()


def fetch_remotive(now_iso: str) -> list[dict[str, Any]]:
    """Récupère les offres depuis l'API publique Remotive."""
    url = "https://remotive.com/api/remote-jobs?limit=120"
    data = json.loads(http_get_bytes(url).decode("utf-8"))
    results: list[dict[str, Any]] = []
    for item in data.get("jobs", []):
        title = (item.get("title") or "").strip()
        link = (item.get("url") or "").strip()
        if not title or not link:
            continue
        desc = clean_html(item.get("description"))
        tags = [str(t) for t in (item.get("tags") or []) if t]
        if item.get("category"):
            tags.append(str(item["category"]))
        results.append(
            {
                "title": title,
                "company": (item.get("company_name") or "Entreprise non précisée").strip(),
                "link": link,
                "location": (item.get("candidate_required_location") or "Remote").strip(),
                "published_at": parse_iso_date(item.get("publication_date"), now_iso),
                "source": "Remotive",
                "tags": tags[:6],
                "description": truncate_text(desc),
                "_raw_desc": desc,
            }
        )
    return results


def fetch_jobicy(now_iso: str) -> list[dict[str, Any]]:
    """Récupère les offres depuis l'API publique Jobicy."""
    url = "https://jobicy.com/api/v2/remote-jobs?count=50"
    data = json.loads(http_get_bytes(url).decode("utf-8"))
    results: list[dict[str, Any]] = []
    for item in data.get("jobs", []):
        title = html.unescape((item.get("jobTitle") or "").strip())
        link = (item.get("url") or "").strip()
        if not title or not link:
            continue
        desc = clean_html(item.get("jobExcerpt") or item.get("jobDescription"))
        industry = item.get("jobIndustry") or []
        if isinstance(industry, str):
            industry = [industry]
        tags = [html.unescape(str(t)) for t in industry if t]
        results.append(
            {
                "title": title,
                "company": html.unescape(
                    (item.get("companyName") or "Entreprise non précisée").strip()
                ),
                "link": link,
                "location": (item.get("jobGeo") or "Remote").strip(),
                "published_at": parse_iso_date(item.get("pubDate"), now_iso),
                "source": "Jobicy",
                "tags": tags[:6],
                "description": truncate_text(desc),
                "_raw_desc": desc,
            }
        )
    return results


def fetch_arbeitnow(now_iso: str) -> list[dict[str, Any]]:
    """Récupère les offres remote depuis l'API publique Arbeitnow."""
    url = "https://www.arbeitnow.com/api/job-board-api"
    data = json.loads(http_get_bytes(url).decode("utf-8"))
    results: list[dict[str, Any]] = []
    for item in data.get("data", []):
        if not item.get("remote"):
            continue
        title = (item.get("title") or "").strip()
        link = (item.get("url") or "").strip()
        if not title or not link:
            continue
        desc = clean_html(item.get("description"))
        tags = [str(t) for t in (item.get("tags") or []) if t]
        results.append(
            {
                "title": title,
                "company": (item.get("company_name") or "Entreprise non précisée").strip(),
                "link": link,
                "location": (item.get("location") or "Remote").strip(),
                "published_at": parse_iso_date(item.get("created_at"), now_iso),
                "source": "Arbeitnow",
                "tags": tags[:6],
                "description": truncate_text(desc),
                "_raw_desc": desc,
            }
        )
    return results


def fetch_remoteok(now_iso: str) -> list[dict[str, Any]]:
    """Récupère les offres depuis l'API publique RemoteOK."""
    url = "https://remoteok.com/api"
    data = json.loads(http_get_bytes(url).decode("utf-8"))
    results: list[dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict) or "position" not in item:
            continue
        title = (item.get("position") or "").strip()
        link = (item.get("url") or "").strip()
        if link and link.startswith("/"):
            link = f"https://remoteok.com{link}"
        if not title or not link:
            continue
        desc = clean_html(item.get("description"))
        tags = [str(t) for t in (item.get("tags") or []) if t]
        results.append(
            {
                "title": title,
                "company": (item.get("company") or "Entreprise non précisée").strip(),
                "link": link,
                "location": (item.get("location") or "Remote").strip() or "Remote",
                "published_at": parse_iso_date(item.get("date"), now_iso),
                "source": "RemoteOK",
                "tags": tags[:6],
                "description": truncate_text(desc),
                "_raw_desc": desc,
            }
        )
    return results


def fetch_wwr_rss(feed_url: str, source_label: str, now_iso: str) -> list[dict[str, Any]]:
    """Récupère et parse un flux RSS We Work Remotely."""
    raw_xml = http_get_bytes(feed_url)
    root = ET.fromstring(raw_xml)
    results: list[dict[str, Any]] = []

    for item in root.findall("./channel/item"):
        raw_title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if not raw_title or not link:
            continue

        # WWR formate souvent le titre en "Company: Role"
        if ":" in raw_title:
            company_part, role_part = raw_title.split(":", 1)
            company = company_part.strip()
            title = role_part.strip()
        else:
            company = "Entreprise non précisée"
            title = raw_title

        desc = clean_html(item.findtext("description"))
        pub_date = item.findtext("pubDate")
        categories = [c.text.strip() for c in item.findall("category") if c.text]
        results.append(
            {
                "title": title,
                "company": company,
                "link": link,
                "location": "Remote",
                "published_at": parse_iso_date(pub_date, now_iso),
                "source": source_label,
                "tags": categories[:6],
                "description": truncate_text(desc),
                "_raw_desc": desc,
            }
        )
    return results


def fetch_greenhouse_board(
    board_slug: str, company_name: str, now_iso: str
) -> list[dict[str, Any]]:
    """Récupère les offres depuis une API publique Greenhouse (ex: AI Trainer / EdTech)."""
    url = f"https://boards-api.greenhouse.io/v1/boards/{board_slug}/jobs?content=true"
    data = json.loads(http_get_bytes(url).decode("utf-8"))
    results: list[dict[str, Any]] = []
    for item in data.get("jobs", []):
        title = (item.get("title") or "").strip()
        link = (item.get("absolute_url") or "").strip()
        if not title or not link:
            continue
        loc = ((item.get("location") or {}).get("name") or "Remote").strip()
        desc = clean_html(item.get("content"))
        depts = [
            str(d.get("name"))
            for d in (item.get("departments") or [])
            if isinstance(d, dict) and d.get("name")
        ]
        results.append(
            {
                "title": title,
                "company": company_name,
                "link": link,
                "location": loc,
                "published_at": parse_iso_date(item.get("updated_at"), now_iso),
                "source": company_name,
                "tags": depts[:6],
                "description": truncate_text(desc),
                "_raw_desc": desc,
            }
        )
    return results


def fetch_alwadifa_maroc(section: str, now_iso: str) -> list[dict[str, Any]]:
    """
    Récupère les offres marocaines depuis alwadifa-maroc.com (/offre/public ou /offre/prive).
    """
    url = f"https://alwadifa-maroc.com/offre/{section}"
    raw_html = http_get_bytes(url).decode("utf-8", errors="replace")
    results: list[dict[str, Any]] = []
    sector = "public" if section == "public" else "prive"
    source_label = "Alwadifa Maroc (Public)" if section == "public" else "Alwadifa Maroc (Privé)"

    pattern = re.compile(
        r'<a\s+href="(/offre/show/id/\d+)"\s+class="title-link">(.*?)</a>.*?'
        r'<div\s+class="content-description">\s*<p>(.*?)</p>.*?'
        r'<div\s+class="content-meta">\s*<span>(\d{4}-\d{2}-\d{2})</span>',
        re.DOTALL | re.IGNORECASE,
    )

    for match in pattern.finditer(raw_html):
        rel_link, raw_title, raw_desc, date_str = match.groups()
        title = clean_html(raw_title)
        desc = clean_html(raw_desc)
        if not title:
            continue
        alt_match = re.search(r'alt="([^"]+)"', raw_title)
        company = html.unescape(alt_match.group(1)).strip() if alt_match else (
            "Administration / État (Maroc)" if sector == "public" else "Entreprise privée (Maroc)"
        )
        results.append(
            {
                "title": title,
                "company": company,
                "link": f"https://alwadifa-maroc.com{rel_link}",
                "location": "Maroc",
                "published_at": parse_iso_date(f"{date_str}T09:00:00Z", now_iso),
                "source": source_label,
                "tags": ["Maroc", "Public (État)" if sector == "public" else "Privé"],
                "description": truncate_text(desc),
                "_raw_desc": desc,
                "_scope_hint": "maroc",
                "_sector_hint": sector,
                "_default_category": "emploi-public-maroc" if sector == "public" else None,
            }
        )
    return results


def fetch_alwadifa_club_rss(now_iso: str) -> list[dict[str, Any]]:
    """Récupère les offres marocaines (Emploi Public & Privé) depuis le flux RSS Alwadifa Club."""
    url = "https://alwadifa-club.com/feed/"
    raw_xml = http_get_bytes(url)
    root = ET.fromstring(raw_xml)
    results: list[dict[str, Any]] = []

    for item in root.findall("./channel/item"):
        title = clean_html(item.findtext("title"))
        link = (item.findtext("link") or "").strip()
        if not title or not link:
            continue
        desc = clean_html(item.findtext("description"))
        pub_date = item.findtext("pubDate")
        categories = [c.text.strip() for c in item.findall("category") if c.text]
        is_public = any("الوظيفة العمومية" in c or "emploi-public" in link for c in categories)
        sector = "public" if is_public else "prive"
        results.append(
            {
                "title": title,
                "company": "Administration / État (Maroc)" if is_public else "Secteur Privé (Maroc)",
                "link": link,
                "location": "Maroc",
                "published_at": parse_iso_date(pub_date, now_iso),
                "source": "Alwadifa Club Maroc",
                "tags": categories[:5],
                "description": truncate_text(desc),
                "_raw_desc": desc,
                "_scope_hint": "maroc",
                "_sector_hint": sector,
                "_default_category": "emploi-public-maroc" if is_public else None,
            }
        )
    return results


def detect_scope_modality_sector(
    item: dict[str, Any], raw_desc: str
) -> tuple[str, str, str]:
    """
    Détermine :
    - scope: 'maroc' | 'international'
    - modality: 'presentiel' | 'remote' | 'hybride'
    - sector: 'public' | 'prive'
    """
    text = f"{item.get('title', '')} {item.get('location', '')} {raw_desc} {' '.join(item.get('tags', []))}".lower()

    scope = item.get("_scope_hint")
    if not scope:
        if any(
            k in text
            for k in (
                "maroc",
                "morocco",
                "casablanca",
                "rabat",
                "tanger",
                "marrakech",
                "agadir",
                "salé",
                "kénitra",
                "المغرب",
            )
        ):
            scope = "maroc"
        else:
            scope = "international"

    sector = item.get("_sector_hint")
    if not sector:
        if any(
            k in text
            for k in (
                "الوظيفة العمومية",
                "وزارة",
                "مباراة توظيف",
                "fonction publique",
                "ministère",
                "université",
                "faculté",
                "ofppt",
                "emploi public",
                "concours",
                "public sector",
            )
        ):
            sector = "public"
        else:
            sector = "prive"

    if scope == "international":
        modality = "remote"
    else:
        if any(k in text for k in ("hybride", "hybrid")):
            modality = "hybride"
        elif any(
            k in text
            for k in ("télétravail", "à distance", "remote", "en ligne", "عن بعد")
        ):
            modality = "remote"
        else:
            modality = "presentiel"

    return scope, modality, sector


def load_json(path: Path) -> dict[str, Any] | None:
    """Charge un fichier JSON s'il existe."""
    if not path.exists():
        return None
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError) as exc:
        print(f"[WARN] Impossible de lire {path}: {exc}", file=sys.stderr)
        return None


def save_json(path: Path, payload: dict[str, Any]) -> None:
    """Écrit un fichier JSON formaté proprement."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")


def compute_counts(jobs: list[dict[str, Any]]) -> dict[str, int]:
    """Calcule le nombre d'offres par catégorie."""
    counts = {cat_id: 0 for cat_id in CATEGORIES}
    for job in jobs:
        cat = job.get("category")
        if cat in counts:
            counts[cat] += 1
    return counts


def is_currently_relevant(job: dict[str, Any]) -> bool:
    """Vérifie qu'une offre historique respecte toujours les filtres actuels."""
    category = job.get("category")
    if category == "emploi-public-maroc":
        return is_target_public_offer(str(job.get("title") or ""))
    if category != "vacation-teaching":
        return True
    classified_category, _ = classify_job(
        str(job.get("title") or ""),
        str(job.get("description") or ""),
        [str(tag) for tag in (job.get("tags") or []) if tag],
    )
    return classified_category == "vacation-teaching"


def prune_old_archives(today: datetime) -> list[str]:
    """Supprime les archives plus anciennes que MAX_ARCHIVE_DAYS jours."""
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    cutoff = (today - timedelta(days=MAX_ARCHIVE_DAYS)).date()
    removed: list[str] = []
    for file_path in sorted(ARCHIVE_DIR.glob("*.json")):
        stem = file_path.stem
        try:
            file_date = datetime.strptime(stem, "%Y-%m-%d").date()
        except ValueError:
            continue
        if file_date < cutoff:
            file_path.unlink()
            removed.append(file_path.name)
    return removed


def collect_existing_ids_and_jobs() -> tuple[set[str], dict[str, dict[str, Any]], list[str]]:
    """
    Collecte tous les identifiants SHA-256 déjà connus depuis latest.json et les archives,
    et retourne aussi les offres existantes indexées par id + la liste des dates archivées.
    """
    seen_ids: set[str] = set()
    jobs_by_id: dict[str, dict[str, Any]] = {}
    available_dates: list[str] = []

    latest = load_json(LATEST_FILE)
    if latest and isinstance(latest.get("jobs"), list):
        for job in latest["jobs"]:
            jid = job.get("id")
            if jid:
                seen_ids.add(jid)
                jobs_by_id[jid] = job

    if ARCHIVE_DIR.exists():
        for archive_file in sorted(ARCHIVE_DIR.glob("*.json"), reverse=True):
            date_str = archive_file.stem
            if re.match(r"^\d{4}-\d{2}-\d{2}$", date_str):
                available_dates.append(date_str)
            data = load_json(archive_file)
            if data and isinstance(data.get("jobs"), list):
                for job in data["jobs"]:
                    jid = job.get("id")
                    if jid:
                        seen_ids.add(jid)
                        if jid not in jobs_by_id:
                            jobs_by_id[jid] = job

    return seen_ids, jobs_by_id, available_dates


def main() -> int:
    now = datetime.now(timezone.utc)
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    today_str = now.strftime("%Y-%m-%d")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Nettoyer les archives expirées (> 30 jours)
    pruned_files = prune_old_archives(now)
    if pruned_files:
        print(f"[INFO] Archives expirées supprimées : {', '.join(pruned_files)}")

    # 2. Charger l'existant pour la déduplication
    seen_ids, existing_jobs_by_id, available_dates = collect_existing_ids_and_jobs()
    print(f"[INFO] Offres déjà connues en historique : {len(seen_ids)}")

    # 3. Interroger toutes les sources publiques
    sources: list[tuple[str, Any]] = [
        ("Remotive", lambda: fetch_remotive(now_iso)),
        ("Jobicy", lambda: fetch_jobicy(now_iso)),
        ("Arbeitnow", lambda: fetch_arbeitnow(now_iso)),
        ("RemoteOK", lambda: fetch_remoteok(now_iso)),
        (
            "WeWorkRemotely (Dev)",
            lambda: fetch_wwr_rss(
                "https://weworkremotely.com/categories/remote-programming-jobs.rss",
                "WeWorkRemotely",
                now_iso,
            ),
        ),
        (
            "WeWorkRemotely (Design)",
            lambda: fetch_wwr_rss(
                "https://weworkremotely.com/categories/remote-design-jobs.rss",
                "WeWorkRemotely",
                now_iso,
            ),
        ),
        (
            "WeWorkRemotely (Other)",
            lambda: fetch_wwr_rss(
                "https://weworkremotely.com/categories/all-other-remote-jobs.rss",
                "WeWorkRemotely",
                now_iso,
            ),
        ),
        (
            "Meridial (AI Trainer / Ed)",
            lambda: fetch_greenhouse_board("agency", "Meridial", now_iso),
        ),
        (
            "Alwadifa Maroc (Public)",
            lambda: fetch_alwadifa_maroc("public", now_iso),
        ),
        (
            "Alwadifa Maroc (Privé)",
            lambda: fetch_alwadifa_maroc("prive", now_iso),
        ),
        (
            "Alwadifa Club Maroc",
            lambda: fetch_alwadifa_club_rss(now_iso),
        ),
    ]

    raw_candidates: list[dict[str, Any]] = []
    for name, fetcher in sources:
        try:
            items = fetcher()
            print(f"[OK] {name}: {len(items)} offres brutes récupérées")
            raw_candidates.extend(items)
        except (urllib.error.URLError, TimeoutError, ET.ParseError, ValueError, OSError) as exc:
            print(f"[WARN] Échec source {name}: {exc}", file=sys.stderr)

    # 4. Filtrer par mots-clés et dédupliquer par SHA-256 (titre|lien)
    new_jobs: list[dict[str, Any]] = []
    run_seen_ids: set[str] = set(seen_ids)

    for item in raw_candidates:
        raw_desc = item.pop("_raw_desc", item["description"])
        default_cat = item.pop("_default_category", None)
        if default_cat == "emploi-public-maroc" and not is_target_public_offer(item["title"]):
            continue
        category_id, matched_keywords = classify_job(
            item["title"], raw_desc, item["tags"]
        )
        if not category_id:
            if default_cat:
                category_id = default_cat
            else:
                continue

        scope, modality, sector = detect_scope_modality_sector(item, raw_desc)
        item.pop("_scope_hint", None)
        item.pop("_sector_hint", None)

        job_id = make_job_id(item["title"], item["link"])
        if job_id in run_seen_ids:
            continue

        run_seen_ids.add(job_id)
        job_record = {
            "id": job_id,
            "title": item["title"],
            "company": item["company"],
            "link": item["link"],
            "location": item["location"],
            "scope": scope,
            "modality": modality,
            "sector": sector,
            "category": category_id,
            "category_label": CATEGORIES[category_id]["label"],
            "matched_keywords": matched_keywords,
            "tags": item["tags"],
            "source": item["source"],
            "description": item["description"],
            "published_at": item["published_at"],
            "fetched_at": now_iso,
        }
        new_jobs.append(job_record)

    print(f"[INFO] Nouvelles offres pertinentes détectées : {len(new_jobs)}")

    # Si aucune nouvelle offre et aucune archive supprimée (et latest.json existe), ne rien modifier
    if not new_jobs and not pruned_files and LATEST_FILE.exists():
        print("[INFO] Aucune nouveauté : fichiers data/ inchangés.")
        return 0

    # 5. Mettre à jour l'archive figée du jour (data/archive/YYYY-MM-DD.json)
    today_archive_path = ARCHIVE_DIR / f"{today_str}.json"
    if new_jobs or not today_archive_path.exists():
        existing_today = load_json(today_archive_path) or {}
        today_jobs: list[dict[str, Any]] = [
            job
            for job in (existing_today.get("jobs") or [])
            if is_currently_relevant(job)
        ]
        today_ids = {j.get("id") for j in today_jobs}
        for job in new_jobs:
            if job["id"] not in today_ids:
                today_jobs.append(job)
                today_ids.add(job["id"])

        today_jobs.sort(key=lambda j: (j.get("published_at", ""), j.get("fetched_at", "")), reverse=True)
        if today_jobs or not today_archive_path.exists():
            save_json(
                today_archive_path,
                {
                    "date": today_str,
                    "updated_at": now_iso,
                    "total_jobs": len(today_jobs),
                    "counts_by_category": compute_counts(today_jobs),
                    "jobs": today_jobs,
                },
            )
            if today_str not in available_dates:
                available_dates.insert(0, today_str)

    # Recalculer la liste des dates disponibles triées décroissantes
    available_dates = sorted(
        [
            p.stem
            for p in ARCHIVE_DIR.glob("*.json")
            if re.match(r"^\d{4}-\d{2}-\d{2}$", p.stem)
        ],
        reverse=True,
    )

    # 6. Construire data/latest.json (borné à MAX_LATEST_JOBS = 300)
    for job in new_jobs:
        existing_jobs_by_id[job["id"]] = job

    existing_jobs_by_id = {
        job_id: job
        for job_id, job in existing_jobs_by_id.items()
        if is_currently_relevant(job)
    }

    all_recent_jobs = list(existing_jobs_by_id.values())
    all_recent_jobs.sort(
        key=lambda j: (j.get("published_at", ""), j.get("fetched_at", "")),
        reverse=True,
    )
    bounded_jobs = all_recent_jobs[:MAX_LATEST_JOBS]

    latest_payload = {
        "updated_at": now_iso,
        "total_jobs": len(bounded_jobs),
        "max_jobs_limit": MAX_LATEST_JOBS,
        "max_archive_days": MAX_ARCHIVE_DAYS,
        "available_dates": available_dates,
        "counts_by_category": compute_counts(bounded_jobs),
        "categories": [
            {"id": cid, "label": cfg["label"]} for cid, cfg in CATEGORIES.items()
        ],
        "jobs": bounded_jobs,
    }
    save_json(LATEST_FILE, latest_payload)
    print(
        f"[OK] {LATEST_FILE.relative_to(ROOT_DIR)} mis à jour ({len(bounded_jobs)} offres, {len(available_dates)} dates)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
