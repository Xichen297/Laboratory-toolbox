# =========================
# GROBID PDF解析工具
# =========================
# 独立脚本：遍历 paper 目录下所有论文，
# 调用本地 GROBID 服务将每篇论文的 PDF 转为 XML 和 Markdown。
#
# 用法：
#   python grobid_process.py
# =========================

import os
import time
import requests
from bs4 import BeautifulSoup

# 论文根目录（与 main.py 保持一致）
PAPER_ROOT = os.path.join(os.path.dirname(__file__), "paper")


def check_grobid():
    """
    检查本地 GROBID 服务是否启动
    """
    url = "http://localhost:8070/api/isalive"

    try:
        r = requests.get(url, timeout=5)
        if r.text.strip() == "true":
            print("✓ GROBID服务正常")
            return True
    except Exception:
        pass

    print(
        """
✗ GROBID未启动

请运行:

docker ps

确认grobid容器运行

测试:

curl.exe http://localhost:8070/api/isalive

"""
    )
    return False


def grobid_convert(pdf_path, paper_dir):
    """
    调用本地 GROBID 将单篇 PDF 转为 TEI XML 和 Markdown

    流程:
    PDF → TEI XML → Markdown

    返回:
        成功返回 Markdown 路径，失败返回 None
    """
    api_url = "http://localhost:8070/api/processFulltextDocument"

    try:
        print("    调用本地GROBID...")

        with open(pdf_path, "rb") as f:
            files = {
                "input": (
                    os.path.basename(pdf_path),
                    f,
                    "application/pdf"
                )
            }
            response = requests.post(
                api_url,
                files=files,
                headers={"Accept": "application/xml"},
                timeout=300
            )

        if response.status_code != 200:
            print(f"    ✗ GROBID失败:{response.status_code}")
            print(response.text[:300])
            return None

        xml = response.text

        # =====================
        # 保存XML
        # =====================
        xml_path = os.path.join(paper_dir, "paper.xml")
        with open(xml_path, "w", encoding="utf-8") as f:
            f.write(xml)
        print("    ✓ XML生成成功")

        # =====================
        # XML转Markdown
        # =====================
        soup = BeautifulSoup(xml, "xml")
        markdown = []

        # 作者信息（只在teiHeader中查找，避免把参考文献作者包含进来）
        analytic = soup.find("analytic")
        authors = analytic.find_all("author") if analytic else []

        if authors:
            author_text = []
            for author in authors:
                persname = author.find("persName")
                if persname:
                    name = persname.get_text(" ", strip=True)
                    if name:
                        author_text.append(name)

            if author_text:
                markdown.append(
                    "\n## Authors\n\n"
                    + "\n".join(["- " + a for a in author_text])
                )

        # 标题
        title = soup.find("title")
        if title:
            markdown.append("# " + title.text.strip())

        # 摘要
        abstract = soup.find("abstract")
        if abstract:
            markdown.append(
                "\n## Abstract\n"
                + abstract.get_text(" ", strip=True)
            )

        # 正文
        body = soup.find("body")
        if body:
            for div in body.find_all("div", recursive=False):
                head = div.find("head")
                if head:
                    markdown.append("\n## " + head.text.strip())
                for p in div.find_all("p"):
                    text = p.get_text(" ", strip=True)
                    if text:
                        markdown.append(text)

        # 参考文献
        references = soup.find("listBibl")
        if references:
            markdown.append("\n## References\n")
            refs = references.find_all(["biblStruct", "bibl"])
            for i, ref in enumerate(refs, start=1):
                text = ref.get_text(" ", strip=True)
                if text:
                    markdown.append(f"{i}. {text}")

        # 保存Markdown
        md_path = os.path.join(paper_dir, "paper.md")
        with open(md_path, "w", encoding="utf-8") as f:
            f.write("\n\n".join(markdown))
        print("    ✓ Markdown生成成功")

        return md_path

    except Exception as e:
        print("    ✗ GROBID异常:", e)
        return None


def process_paper(paper_dir):
    """
    处理单篇论文：已有 XML/Markdown 则跳过，否则执行 GROBID 转换

    返回:
        "no_pdf"   无PDF文件
        "skipped"  已有XML和Markdown
        "ok"       本次转换成功
        "failed"   转换失败
    """
    pdf_path = os.path.join(paper_dir, "paper.pdf")

    if not os.path.exists(pdf_path):
        return "no_pdf"

    xml_path = os.path.join(paper_dir, "paper.xml")
    md_path = os.path.join(paper_dir, "paper.md")

    if os.path.exists(xml_path) and os.path.exists(md_path):
        print(f"    XML和Markdown已存在: {os.path.basename(paper_dir)}")
        return "skipped"

    print(f"    重新执行GROBID: {os.path.basename(paper_dir)}")
    return "ok" if grobid_convert(pdf_path, paper_dir) else "failed"


def func():
    """
    遍历 paper 目录（paper/<分组>/<论文标题>/）下所有论文并做 GROBID 处理
    """
    if not check_grobid():
        return

    if not os.path.isdir(PAPER_ROOT):
        print(f"✗ 目录不存在: {PAPER_ROOT}")
        return

    total = 0        # 发现的有效论文总数（含已有产物）
    processed = 0    # 本次新转换成功数
    skipped = 0      # 已存在跳过数
    failed = 0       # 转换失败数

    # 第一层：分组目录（如 AI_DN、KV_CACHE）
    for group_name in sorted(os.listdir(PAPER_ROOT)):
        group_dir = os.path.join(PAPER_ROOT, group_name)
        if not os.path.isdir(group_dir):
            continue

        print(f"\n===== 分组: {group_name} =====")

        # 第二层：论文目录
        for title_dir in sorted(os.listdir(group_dir)):
            paper_dir = os.path.join(group_dir, title_dir)
            if not os.path.isdir(paper_dir):
                continue

            pdf_path = os.path.join(paper_dir, "paper.pdf")
            if not os.path.exists(pdf_path):
                print(f"  [跳过] 无PDF: {title_dir}")
                continue

            total += 1
            print(f"\n  {title_dir}")

            result = process_paper(paper_dir)

            if result == "ok":
                processed += 1
            elif result == "skipped":
                skipped += 1
            else:
                failed += 1

            # GROBID 批量处理限流
            time.sleep(2)

    # 汇总结果
    print("\n" + "=" * 40)
    print(f"论文总数: {total}")
    print(f"新转换成功: {processed}")
    print(f"已存在跳过: {skipped}")
    print(f"转换失败: {failed}")
    print("=" * 40)


if __name__ == "__main__":
    func()
