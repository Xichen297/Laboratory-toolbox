import sqlite3
import os
import re
import math
import json
import xml.etree.ElementTree as ET
from flask import Flask, render_template, request, send_file, abort, jsonify
from werkzeug.serving import is_running_from_reloader

app = Flask(__name__)

# CORS support for Vue dev server
@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return response

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "db", "papers.db")
PAPER_DIR = os.path.join(BASE_DIR, "paper")

def fs_keyword(keyword):
    """将带空格的原始关键词转为文件系统用的下划线形式."""
    return (keyword or "").replace(' ', '_')

# Folders under paper/ to skip during sync
SKIP_FOLDERS = {"00download-fail"}


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_page_views(conn):
    """Create page_views table if not exists."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS page_views (
            date TEXT PRIMARY KEY,
            count INTEGER DEFAULT 0
        )
    """)
    conn.commit()


def track_page_view():
    """
    增加今天的页面浏览量。如果日期更改，则重置。
    """
    
    """Increment today's page view count. Reset if date changed."""
    today = __import__('datetime').datetime.now().strftime("%Y-%m-%d")
    conn = get_db()
    init_page_views(conn)
    row = conn.execute("SELECT count FROM page_views WHERE date=?", (today,)).fetchone()
    if row:
        conn.execute("UPDATE page_views SET count = count + 1 WHERE date=?", (today,))
    else:
        # New day — clean old entries and start fresh
        conn.execute("DELETE FROM page_views")
        conn.execute("INSERT INTO page_views (date, count) VALUES (?, 1)", (today,))
    conn.commit()
    conn.close()


def get_today_page_views():
    """Get today's page view count."""
    today = __import__('datetime').datetime.now().strftime("%Y-%m-%d")
    conn = get_db()
    init_page_views(conn)
    row = conn.execute("SELECT count FROM page_views WHERE date=?", (today,)).fetchone()
    conn.close()
    return row["count"] if row else 0


def get_folder_name(title):
    name = re.sub(r'[\\/:*?"<>|]', '', title)
    return name[:600]


def get_paper_dir(title, keyword=None):
    """Find a paper folder across the (possibly nested) paper/ tree.
    If keyword is provided, look directly in paper/<keyword>/.
    Otherwise scan recursively under paper/.
    Returns the full path to the paper folder, or None if not found.
    """
    folder = get_folder_name(title)
    if keyword:
        path = os.path.join(PAPER_DIR, fs_keyword(keyword), folder)
        if os.path.isdir(path):
            return path
    for dirpath, dirnames, filenames in os.walk(PAPER_DIR, topdown=True):
        dirnames[:] = [d for d in dirnames if d not in SKIP_FOLDERS]
        if os.path.basename(dirpath) == folder:
            return dirpath
    return None


# =========================
# FTS5 全文搜索
# =========================

def init_fts(conn):
    """Create FTS5 virtual table and triggers if not exists."""
    conn.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS papers_fts USING fts5(
            title,
            authors,
            abstract,
            content='papers',
            content_rowid='id'
        )
    """)
    conn.commit()


def _quote_fts_token(token):
    """Wrap a single FTS5 token in double-quotes if it contains special chars."""
    if token.startswith('"') and token.endswith('"'):
        return token
    if re.search(r'[-*()+"^:~!@#$%&/=<>\[\]{}|?,\\.;]', token):
        return f'"{token}"'
    return token


def build_fts_query(user_query):
    """Convert user query to FTS5 syntax. Default: AND between terms."""
    if not user_query:
        return None
    upper = user_query.upper()
    if any(op in upper for op in (' AND ', ' OR ', ' NOT ')):
        return user_query
    tokens = re.findall(r'"[^"]*"|\S+', user_query)
    if not tokens:
        return None
    quoted = [_quote_fts_token(t) for t in tokens]
    if len(quoted) == 1:
        return quoted[0]
    return ' AND '.join(quoted)


# =========================
# 同步 paper 文件夹 → 数据库
# =========================

NS = {"tei": "http://www.tei-c.org/ns/1.0"}


def normalize_arxiv_id(raw):
    """Strip version suffix and whitespace from an arXiv ID."""
    if not raw:
        return None
    return re.sub(r'v\d+$', '', raw.strip())


def parse_info_md(filepath):
    """Parse info.md and return dict with title, authors, abstract, arxiv_id.
    Returns None if the file is empty or contains no useful data."""
    with open(filepath, "r", encoding="utf-8") as f:
        text = f.read().strip()
    if not text:
        return None

    title = None
    authors = ""
    abstract = ""
    arxiv_id = None
    ieee_id = None
    published = ""
    updated = ""
    url = ""
    pdf_url = ""

    # Title: first line starting with "# "
    m = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    if m:
        title = m.group(1).strip()

    # Bold metadata lines: **Key:** value
    for m in re.finditer(r"^\*\*(.+?):\*\*[ \t]*(.*)$", text, re.MULTILINE):
        key = m.group(1).strip()
        value = m.group(2).strip()
        if key == "Authors":
            authors = value
        elif key == "ArXiv ID":
            arxiv_id = value
        elif key == "IEEE ID":
            ieee_id = value
        elif key == "Published":
            published = value
        elif key == "Updated":
            updated = value
        elif key == "URL":
            url = value
        elif key == "PDF":
            pdf_url = value

    # Abstract: everything after "## Abstract"
    abs_match = re.search(r"^##\s+Abstract\s*\n+(.*)", text, re.MULTILINE | re.DOTALL)
    if abs_match:
        abstract = abs_match.group(1).strip()

    # Unified paper id: arXiv first, then IEEE (ieee-<id> stored in arxiv_id column)
    unified = normalize_arxiv_id(arxiv_id)
    if not unified and ieee_id:
        unified = f"ieee-{ieee_id.strip()}"

    return {
        "title": title,
        "authors": authors,
        "abstract": abstract,
        "arxiv_id": unified,
        "published": published,
        "updated": updated,
        "arxiv_url": url,
        "pdf_url": pdf_url,
    }


def parse_paper_xml(filepath):
    """Parse TEI XML and return dict with title, authors, abstract, arxiv_id, published.
    Returns None on parse error."""
    try:
        tree = ET.parse(filepath)
        root = tree.getroot()
    except Exception:
        return None

    # Title
    title_el = root.find(".//tei:titleStmt/tei:title[@type='main']", NS)
    title = title_el.text.strip() if title_el is not None and title_el.text else None

    # Authors — scope to sourceDesc to avoid picking up reference authors
    authors = []
    for author_el in root.findall(".//tei:sourceDesc//tei:analytic/tei:author", NS):
        pers = author_el.find("tei:persName", NS)
        if pers is not None:
            forenames = [f.text or "" for f in pers.findall("tei:forename", NS)]
            surname_el = pers.find("tei:surname", NS)
            surname = surname_el.text or "" if surname_el is not None else ""
            full = " ".join(forenames + [surname]).strip()
            if full:
                authors.append(full)

    # Abstract
    abstract = ""
    abs_el = root.find(".//tei:profileDesc/tei:abstract", NS)
    if abs_el is not None:
        # The abstract text is in a nested div/p with the TEI namespace
        p_el = abs_el.find(".//{http://www.tei-c.org/ns/1.0}p")
        if p_el is not None and p_el.text:
            abstract = p_el.text.strip()

    # arXiv ID
    arxiv_id = None
    for idno in root.findall(".//tei:idno[@type='arXiv']", NS):
        if idno.text:
            # Format: "arXiv:1412.2539v1[cond-mat.mes-hall]"
            m = re.search(r"arXiv:(\d+\.\d+|[a-z-]+/\d+)", idno.text.strip())
            if m:
                arxiv_id = m.group(1)
                break

    # Published date — try multiple locations
    published = None
    for xpath in [
        ".//tei:publicationStmt/tei:date[@type='published']",
        ".//tei:monogr//tei:date[@type='published']",
        ".//tei:monogr//tei:date",
        ".//tei:imprint/tei:date[@type='published']",
        ".//tei:imprint/tei:date",
    ]:
        date_el = root.find(xpath, NS)
        if date_el is not None and date_el.get("when"):
            published = date_el.get("when")
            break

    return {
        "title": title,
        "authors": ", ".join(authors),
        "abstract": abstract,
        "arxiv_id": normalize_arxiv_id(arxiv_id),
        "published": published,
    }


def sync_papers():
    """Scan paper/<keyword>/ folders and sync with the database."""
    if not os.path.isdir(PAPER_DIR):
        return

    conn = get_db()
    init_fts(conn)
    existing = {
        row["arxiv_id"]: row["title"]
        for row in conn.execute("SELECT arxiv_id, title FROM papers").fetchall()
    }

    # Build a title→arxiv_id reverse index for matching fallback cases
    title_to_id = {}
    for row in conn.execute("SELECT arxiv_id, title FROM papers").fetchall():
        if row["title"]:
            title_to_id[row["title"]] = row["arxiv_id"]

    # Collect all paper folders: walk recursively (supports paper/<group>/<folder>/<title>/)
    all_folders = []  # (folder_name, keyword, folder_path)
    for dirpath, dirnames, filenames in os.walk(PAPER_DIR, topdown=True):
        dirnames[:] = [d for d in dirnames if d not in SKIP_FOLDERS]
        if "info.md" not in filenames and "paper.xml" not in filenames:
            continue
        rel = os.path.relpath(dirpath, PAPER_DIR)
        if rel == ".":
            continue
        parts = rel.replace(os.sep, "/").split("/")
        keyword = "/".join(parts[:-1]).replace("_", " ")
        folder = parts[-1]
        all_folders.append((folder, keyword, dirpath))

    seen_arxiv_ids = set()

    for folder, keyword, folder_path in all_folders:
        info_path = os.path.join(folder_path, "info.md")
        xml_path = os.path.join(folder_path, "paper.xml")

        meta = None
        published = None

        # Try info.md first
        md = parse_info_md(info_path) if os.path.isfile(info_path) else None
        if md and md["title"] and md["arxiv_id"]:
            meta = md
            published = md.get("published") or None
            if os.path.isfile(xml_path):
                xml_data = parse_paper_xml(xml_path)
                if xml_data and xml_data.get("published"):
                    published = xml_data["published"]

        # Fallback: parse XML
        xml_data = None
        if meta is None and os.path.isfile(xml_path):
            xml_data = parse_paper_xml(xml_path)
            if xml_data and xml_data["title"]:
                if xml_data["arxiv_id"]:
                    meta = xml_data
                    published = xml_data.get("published")
                else:
                    matched_id = title_to_id.get(xml_data["title"])
                    if matched_id:
                        meta = xml_data
                        meta["arxiv_id"] = matched_id
                        published = xml_data.get("published")

        if meta is None:
            continue

        seen_arxiv_ids.add(meta["arxiv_id"])

        if meta["arxiv_id"] in existing:
            conn.execute("""
                UPDATE papers
                SET title=COALESCE(NULLIF(?, ''), title),
                    authors=COALESCE(NULLIF(?, ''), authors),
                    abstract=COALESCE(NULLIF(?, ''), abstract),
                    published=COALESCE(NULLIF(?, ''), published),
                    updated=COALESCE(NULLIF(?, ''), updated),
                    arxiv_url=COALESCE(NULLIF(?, ''), arxiv_url),
                    pdf_url=COALESCE(NULLIF(?, ''), pdf_url),
                    status=COALESCE(status, 'active'),
                    keyword=?
                WHERE arxiv_id=?
            """, (meta["title"], meta["authors"], meta["abstract"],
                  meta.get("published") or "", meta.get("updated") or "",
                  meta.get("arxiv_url") or "", meta.get("pdf_url") or "",
                  keyword, meta["arxiv_id"]))
        else:
            conn.execute("""
                INSERT INTO papers
                    (arxiv_id, title, authors, published, updated, abstract,
                     arxiv_url, pdf_url, keyword, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
            """, (meta["arxiv_id"], meta["title"], meta["authors"],
                  meta.get("published") or published or "", meta.get("updated") or "",
                  meta["abstract"], meta.get("arxiv_url") or "", meta.get("pdf_url") or "",
                  keyword))
            existing[meta["arxiv_id"]] = meta["title"]

    # Remove papers that are no longer in the folder
    for arxiv_id in existing:
        if arxiv_id not in seen_arxiv_ids:
            conn.execute("DELETE FROM papers WHERE arxiv_id=?", (arxiv_id,))

    # Rebuild FTS index
    conn.execute("INSERT INTO papers_fts(papers_fts) VALUES('rebuild')")

    conn.commit()
    conn.close()


# =========================
# 首页
# =========================

@app.route("/")
def index():
    conn = get_db()

    stats = conn.execute("""
        SELECT
            COUNT(*) AS total,
            COUNT(DISTINCT authors) AS author_count,
            MIN(CASE WHEN published != '' THEN published END) AS earliest,
            MAX(published) AS latest
        FROM papers
    """).fetchone()

    recent = conn.execute("""
        SELECT id, title, authors, published, abstract
        FROM papers
        ORDER BY created_time DESC
        LIMIT 6
    """).fetchall()

    conn.close()
    return render_template("index.html", stats=stats, recent=recent)


# =========================
# 论文列表 / 搜索
# =========================

@app.route("/papers")
def papers():
    q = request.args.get("q", "").strip()
    sort = request.args.get("sort", "relevance")
    year_from = request.args.get("year_from", "").strip()
    year_to = request.args.get("year_to", "").strip()
    author_filter = request.args.get("author", "").strip()
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)

    if per_page not in (10, 20, 50, 100):
        per_page = 20

    conn = get_db()
    init_fts(conn)

    conditions = []
    params = []
    use_fts = False

    if q:
        fts_query = build_fts_query(q)
        if fts_query:
            use_fts = True
        else:
            like = f"%{q}%"
            conditions.append("(p.title LIKE ? OR p.authors LIKE ? OR p.abstract LIKE ?)")
            params.extend([like, like, like])
    else:
        sort = sort if sort != "relevance" else "newest"

    if year_from:
        conditions.append("p.published >= ?")
        params.append(year_from)
    if year_to:
        conditions.append("p.published <= ?")
        params.append(year_to + "-12-31")

    if author_filter:
        conditions.append("p.authors LIKE ?")
        params.append(f"%{author_filter}%")

    where = ""
    if conditions:
        where = "WHERE " + " AND ".join(conditions)

    if use_fts:
        where = (where + " AND") if where else "WHERE"
        where += " p.id IN (SELECT rowid FROM papers_fts WHERE papers_fts MATCH ?)"
        params.append(fts_query)

    sort_map = {
        "relevance": "rank",
        "newest": "p.published DESC",
        "oldest": "p.published ASC",
        "title": "p.title ASC",
    }
    order = sort_map.get(sort, "p.published DESC")

    # Build SELECT clause
    if use_fts and sort == "relevance":
        select_clause = "SELECT p.id, p.title, p.authors, p.published, p.abstract, rank"
        from_clause = "FROM papers_fts f JOIN papers p ON f.rowid = p.id"
        count_sql = f"SELECT COUNT(*) FROM papers p {where}"
        query_sql = f"{select_clause} {from_clause} {where} ORDER BY {order} LIMIT ? OFFSET ?"
    elif use_fts:
        select_clause = "SELECT p.id, p.title, p.authors, p.published, p.abstract"
        from_clause = "FROM papers_fts f JOIN papers p ON f.rowid = p.id"
        count_sql = f"SELECT COUNT(*) FROM papers p {where}"
        query_sql = f"{select_clause} {from_clause} {where} ORDER BY {order} LIMIT ? OFFSET ?"
    else:
        count_sql = f"SELECT COUNT(*) FROM papers p {where}"
        query_sql = f"SELECT p.id, p.title, p.authors, p.published, p.abstract FROM papers p {where} ORDER BY {order} LIMIT ? OFFSET ?"

    total = conn.execute(count_sql, params).fetchone()[0]

    total_pages = max(1, math.ceil(total / per_page))
    page = max(1, min(page, total_pages))
    offset = (page - 1) * per_page

    papers_rows = conn.execute(query_sql, params + [per_page, offset]).fetchall()

    # Year distribution for sidebar
    years = conn.execute("""
        SELECT substr(published,1,4) AS y, COUNT(*) AS c
        FROM papers
        WHERE published IS NOT NULL AND published != ''
        GROUP BY y
        ORDER BY y DESC
    """).fetchall()

    # Top authors for filter hint
    top_authors = []
    if not q and not author_filter:
        author_rows = conn.execute("SELECT authors FROM papers").fetchall()
        author_count = {}
        for r in author_rows:
            for a in [x.strip() for x in r["authors"].split(",") if x.strip()]:
                author_count[a] = author_count.get(a, 0) + 1
        top_authors = sorted(author_count.items(), key=lambda x: -x[1])[:20]

    conn.close()

    return render_template(
        "papers.html",
        papers=papers_rows,
        q=q,
        sort=sort,
        year_from=year_from,
        year_to=year_to,
        author_filter=author_filter,
        page=page,
        per_page=per_page,
        total=total,
        total_pages=total_pages,
        years=years,
        top_authors=top_authors
    )


# =========================
# 论文详情
# =========================

@app.route("/paper/<int:paper_id>")
def detail(paper_id):
    conn = get_db()
    paper = conn.execute("SELECT * FROM papers WHERE id=?", (paper_id,)).fetchone()
    conn.close()

    if paper is None:
        abort(404)

    folder = get_folder_name(paper["title"])
    pdf_path = os.path.join(PAPER_DIR, fs_keyword(paper["keyword"]), folder, "paper.pdf")
    pdf_available = os.path.isfile(pdf_path)

    return render_template("detail.html", paper=paper, pdf_available=pdf_available)


# =========================
# 作者列表
# =========================

@app.route("/authors")
def authors():
    conn = get_db()
    rows = conn.execute("""
        SELECT id, title, authors, published, abstract
        FROM papers
        ORDER BY published DESC
    """).fetchall()
    conn.close()

    author_papers = {}
    for row in rows:
        author_list = [a.strip() for a in row["authors"].split(",") if a.strip()]
        seen_for_paper = set()
        for author in author_list:
            if author in seen_for_paper:
                continue
            seen_for_paper.add(author)
            if author not in author_papers:
                author_papers[author] = []
            author_papers[author].append({
                "id": row["id"],
                "title": row["title"],
                "published": row["published"],
                "abstract": row["abstract"]
            })

    return render_template("authors.html", author_papers=author_papers)


# =========================
# 作者详情页
# =========================

@app.route("/author/<path:name>")
def author_detail(name):
    conn = get_db()
    rows = conn.execute("""
        SELECT id, title, authors, published, abstract
        FROM papers
        WHERE authors LIKE ?
        ORDER BY published DESC
    """, (f"%{name}%",)).fetchall()
    conn.close()

    papers_list = []
    for row in rows:
        author_list = [a.strip() for a in row["authors"].split(",") if a.strip()]
        if name in author_list:
            papers_list.append(row)

    return render_template("author_detail.html", author_name=name, papers=papers_list)


# =========================
# PDF 下载
# =========================

@app.route("/paper/<int:paper_id>/pdf")
@app.route("/api/papers/<int:paper_id>/pdf")
def serve_pdf(paper_id):
    conn = get_db()
    paper = conn.execute("SELECT title, keyword FROM papers WHERE id=?", (paper_id,)).fetchone()
    conn.close()

    if paper is None:
        abort(404)

    folder = get_folder_name(paper["title"])
    pdf_path = os.path.join(PAPER_DIR, fs_keyword(paper["keyword"]), folder, "paper.pdf")
    if not os.path.isfile(pdf_path):
        abort(404)

    safe_title = re.sub(r'[\\/*?:"<>|]', '_', paper["title"])
    return send_file(
        pdf_path,
        mimetype="application/pdf",
        download_name=f"{safe_title}.pdf"
    )


# =========================
# 手动同步
# =========================

@app.route("/sync")
def sync():
    sync_papers()
    return "Sync complete. <a href='/'>Back to home</a>"


# =========================
# API Routes for Vue frontend
# =========================

@app.route("/api/home")
def api_home():
    track_page_view()
    conn = get_db()
    stats = conn.execute("""
        SELECT
            COUNT(*) AS total,
            COUNT(DISTINCT authors) AS author_count,
            MIN(CASE WHEN published != '' THEN published END) AS earliest,
            MAX(published) AS latest
        FROM papers
    """).fetchone()

    recent = conn.execute("""
        SELECT id, title, authors, published, abstract
        FROM papers
        ORDER BY created_time DESC
        LIMIT 6
    """).fetchall()

    conn.close()
    return jsonify({
        "stats": {
            "total": stats["total"],
            "author_count": stats["author_count"],
            "earliest": stats["earliest"],
            "latest": stats["latest"],
            "page_views_today": get_today_page_views(),
        },
        "recent": [dict(r) for r in recent],
    })


@app.route("/api/papers")
def api_papers():
    q = request.args.get("q", "").strip()
    sort = request.args.get("sort", "relevance")
    year_from = request.args.get("year_from", "").strip()
    year_to = request.args.get("year_to", "").strip()
    author_filter = request.args.get("author", "").strip()
    category = request.args.get("category", "").strip()
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)

    if per_page not in (10, 20, 50, 100):
        per_page = 20

    conn = get_db()
    init_fts(conn)

    conditions = []
    params = []
    use_fts = False

    if q:
        fts_query = build_fts_query(q)
        if fts_query:
            use_fts = True
        else:
            like = f"%{q}%"
            conditions.append("(p.title LIKE ? OR p.authors LIKE ? OR p.abstract LIKE ?)")
            params.extend([like, like, like])
    else:
        sort = sort if sort != "relevance" else "newest"

    if year_from:
        conditions.append("p.published >= ?")
        params.append(year_from)
    if year_to:
        conditions.append("p.published <= ?")
        params.append(year_to + "-12-31")

    if author_filter:
        conditions.append("p.authors LIKE ?")
        params.append(f"%{author_filter}%")

    if category:
        conditions.append("p.keyword = ?")
        params.append(category.replace("_", " "))

    where = ""
    if conditions:
        where = "WHERE " + " AND ".join(conditions)

    if use_fts:
        where = (where + " AND") if where else "WHERE"
        where += " p.id IN (SELECT rowid FROM papers_fts WHERE papers_fts MATCH ?)"
        params.append(fts_query)

    sort_map = {
        "relevance": "rank",
        "newest": "p.published DESC",
        "oldest": "p.published ASC",
        "title": "p.title ASC",
    }
    order = sort_map.get(sort, "p.published DESC")

    if use_fts and sort == "relevance":
        select_clause = "SELECT p.id, p.title, p.authors, p.published, p.abstract, rank"
        from_clause = "FROM papers_fts f JOIN papers p ON f.rowid = p.id"
        count_sql = f"SELECT COUNT(*) FROM papers p {where}"
        query_sql = f"{select_clause} {from_clause} {where} ORDER BY {order} LIMIT ? OFFSET ?"
    elif use_fts:
        select_clause = "SELECT p.id, p.title, p.authors, p.published, p.abstract"
        from_clause = "FROM papers_fts f JOIN papers p ON f.rowid = p.id"
        count_sql = f"SELECT COUNT(*) FROM papers p {where}"
        query_sql = f"{select_clause} {from_clause} {where} ORDER BY {order} LIMIT ? OFFSET ?"
    else:
        count_sql = f"SELECT COUNT(*) FROM papers p {where}"
        query_sql = f"SELECT p.id, p.title, p.authors, p.published, p.abstract FROM papers p {where} ORDER BY {order} LIMIT ? OFFSET ?"

    total = conn.execute(count_sql, params).fetchone()[0]
    total_pages = max(1, math.ceil(total / per_page))
    page = max(1, min(page, total_pages))
    offset = (page - 1) * per_page

    papers_rows = conn.execute(query_sql, params + [per_page, offset]).fetchall()

    years = conn.execute("""
        SELECT substr(published,1,4) AS y, COUNT(*) AS c
        FROM papers
        WHERE published IS NOT NULL AND published != ''
        GROUP BY y
        ORDER BY y DESC
    """).fetchall()

    categories = conn.execute("""
        SELECT keyword, COUNT(*) AS c
        FROM papers
        WHERE keyword IS NOT NULL AND keyword != ''
        GROUP BY keyword
        ORDER BY c DESC, keyword ASC
    """).fetchall()

    top_authors = []
    if not q and not author_filter:
        author_rows = conn.execute("SELECT authors FROM papers").fetchall()
        author_count = {}
        for r in author_rows:
            for a in [x.strip() for x in r["authors"].split(",") if x.strip()]:
                author_count[a] = author_count.get(a, 0) + 1
        top_authors = sorted(author_count.items(), key=lambda x: -x[1])[:20]

    conn.close()

    return jsonify({
        "papers": [dict(r) for r in papers_rows],
        "total": total,
        "total_pages": total_pages,
        "page": page,
        "per_page": per_page,
        "years": [dict(r) for r in years],
        "categories": [{"name": fs_keyword(r["keyword"]), "count": r["c"]} for r in categories],
        "top_authors": [{"name": name, "count": count} for name, count in top_authors],
    })


@app.route("/api/papers/<int:paper_id>")
def api_detail(paper_id):
    conn = get_db()
    paper = conn.execute("SELECT * FROM papers WHERE id=?", (paper_id,)).fetchone()
    conn.close()

    if paper is None:
        return jsonify({"error": "Paper not found"}), 404

    folder = get_folder_name(paper["title"])
    pdf_path = os.path.join(PAPER_DIR, fs_keyword(paper["keyword"]), folder, "paper.pdf")
    pdf_available = os.path.isfile(pdf_path)

    return jsonify({
        "paper": dict(paper),
        "pdf_available": pdf_available,
    })


@app.route("/api/papers/<int:paper_id>/analysis")
def api_analysis(paper_id):
    conn = get_db()
    paper = conn.execute("SELECT * FROM papers WHERE id=?", (paper_id,)).fetchone()
    conn.close()

    if paper is None:
        return jsonify({"error": "Paper not found"}), 404

    paper_dir = get_paper_dir(paper["title"], paper["keyword"])
    if not paper_dir:
        return jsonify({"error": "Paper folder not found"}), 404

    analysis_path = os.path.join(paper_dir, "analysis.json")
    if not os.path.isfile(analysis_path):
        return jsonify({"error": "analysis.json not found"}), 404

    # Raw download mode — serve the source file directly
    if request.args.get("raw"):
        safe_title = re.sub(r'[\\/*?:"<>|]', '_', paper["title"])
        return send_file(analysis_path, mimetype="application/json",
                         download_name=f"{safe_title}_analysis.json")

    try:
        with open(analysis_path, "r", encoding="utf-8") as f:
            analysis = json.load(f)
        return jsonify({"analysis": analysis})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/authors")
def api_authors():
    conn = get_db()
    rows = conn.execute("""
        SELECT id, title, authors, published, abstract
        FROM papers
        ORDER BY published DESC
    """).fetchall()
    conn.close()

    author_papers = {}
    for row in rows:
        author_list = [a.strip() for a in row["authors"].split(",") if a.strip()]
        seen_for_paper = set()
        for author in author_list:
            if author in seen_for_paper:
                continue
            seen_for_paper.add(author)
            if author not in author_papers:
                author_papers[author] = []
            author_papers[author].append({
                "id": row["id"],
                "title": row["title"],
                "published": row["published"],
                "abstract": row["abstract"]
            })

    return jsonify({"authors": author_papers})


@app.route("/api/author/<path:name>")
def api_author_detail(name):
    conn = get_db()
    rows = conn.execute("""
        SELECT id, title, authors, published, abstract
        FROM papers
        WHERE authors LIKE ?
        ORDER BY published DESC
    """, (f"%{name}%",)).fetchall()
    conn.close()

    papers_list = []
    for row in rows:
        author_list = [a.strip() for a in row["authors"].split(",") if a.strip()]
        if name in author_list:
            papers_list.append(dict(row))

    return jsonify({"author_name": name, "papers": papers_list})


@app.route("/api/papers/<int:paper_id>/citations")
def api_paper_citations(paper_id):
    conn = get_db()
    paper = conn.execute("SELECT title, keyword FROM papers WHERE id=?", (paper_id,)).fetchone()
    conn.close()

    if paper is None:
        return jsonify({"error": "Paper not found"}), 404

    folder = get_folder_name(paper["title"])
    cite_db_path = os.path.join(PAPER_DIR, fs_keyword(paper["keyword"]), folder, "cite_ref.db")

    if not os.path.isfile(cite_db_path):
        return jsonify({"references": [], "citations": []})

    cite_conn = sqlite3.connect(cite_db_path)
    cite_conn.row_factory = sqlite3.Row

    refs = cite_conn.execute(
        "SELECT * FROM references_papers ORDER BY citation_count DESC"
    ).fetchall()
    cites = cite_conn.execute(
        "SELECT * FROM citations_papers ORDER BY citation_count DESC"
    ).fetchall()
    cite_conn.close()

    # Look up local paper IDs by title
    main_conn = get_db()
    refs_out = [_attach_local_id(main_conn, dict(r)) for r in refs]
    cites_out = [_attach_local_id(main_conn, dict(r)) for r in cites]
    main_conn.close()

    return jsonify({
        "references": refs_out,
        "citations": cites_out,
    })


def _attach_local_id(conn, entry):
    """Check if a citation entry matches a local paper by title, add local_id if so."""
    title = (entry.get("title") or "").strip()
    if title:
        row = conn.execute(
            "SELECT id FROM papers WHERE title = ? LIMIT 1", (title,)
        ).fetchone()
        if row:
            entry["local_id"] = row["id"]
    return entry


@app.route("/api/sync")
def api_sync():
    sync_papers()
    return jsonify({"status": "ok", "message": "Sync complete"})


# =========================
# 文献智能助手 RAG 接口（独立模块 rag/chat_api.py）
# =========================

from rag.chat_api import rag_bp, warmup_rag  # noqa: E402

app.register_blueprint(rag_bp)


# =========================
# 每日论文 RSS 订阅接口（独立模块 backend/routes/rss.py）
# =========================

from backend.routes.rss import rss_bp  # noqa: E402

app.register_blueprint(rss_bp)


if __name__ == "__main__":
    sync_papers()

    # 自动启动 RAG 文献助手：后台线程加载 Embedding 模型 + FAISS 索引 + LLM，
    # 不阻塞服务启动；加载完成后控制台会打印 "[RAG] 文献智能助手后端就绪"。
    # debug 重载模式下父进程仅作监视，模型只在真正提供服务的子进程中加载（避免重复占内存）。
    if not app.debug or is_running_from_reloader():
        warmup_rag()

    # 端口可用环境变量 BACKEND_PORT 覆盖（启动脚本配置），默认 6173
    app.run(debug=True, host="127.0.0.1", port=int(os.environ.get("BACKEND_PORT", 6173)))
