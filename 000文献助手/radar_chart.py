"""
论文雷达图生成
==============
读取 paper/ 下所有 rule_filter.json，根据 vector_score 绘制类别雷达图，
保存为 radar.png 放在对应论文目录下。
"""

import os
import json
import argparse
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# ============================
# 中文字体配置（Windows）
# ============================

# 尝试设置中文字体
for font_name in ["Microsoft YaHei", "SimHei", "SimSun", "KaiTi", "FangSong"]:
    try:
        matplotlib.font_manager.findfont(font_name, fallback_to_default=False)
        plt.rcParams["font.sans-serif"] = [font_name, "DejaVu Sans"]
        break
    except Exception:
        continue
plt.rcParams["axes.unicode_minus"] = False

PAPER_ROOT = "paper"
OUTPUT_FILE = "radar.png"
FIG_SIZE = (6, 6)
DPI = 150


def make_radar(categories, vector_score, title, save_path):
    """
    根据类别名称和矢量分数绘制雷达图。
    categories: [str]  类别名称列表
    vector_score: [int]  各类别命中关键词数
    title: str  论文标题（用于图表标题）
    save_path: str  图片保存路径
    """
    N = len(categories)
    if N < 3:
        # 少于 3 个类别无法形成多边形，跳过
        return

    # 计算每个轴的角度
    angles = np.linspace(0, 2 * np.pi, N, endpoint=False).tolist()
    angles += angles[:1]  # 闭合

    values = vector_score + vector_score[:1]

    fig, ax = plt.subplots(figsize=FIG_SIZE, subplot_kw={"projection": "polar"})
    ax.set_theta_offset(np.pi / 2)
    ax.set_theta_direction(-1)

    # 绘制
    ax.fill(angles, values, alpha=0.25, color="#3b82f6")
    ax.plot(angles, values, "o-", linewidth=2, color="#2563eb", markersize=6)

    # 设置轴标签
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(categories, fontsize=11)

    # Y 轴：根据最大值调整刻度
    max_val = max(vector_score) if vector_score and max(vector_score) > 0 else 1
    y_ticks = list(range(0, max_val + 2))
    ax.set_yticks(y_ticks)
    ax.set_yticklabels([str(t) for t in y_ticks], fontsize=8)
    ax.set_ylim(0, max_val + 1)

    # 网格
    ax.grid(True, linestyle="--", alpha=0.6)

    # 标题（截断过长标题）
    short_title = title[:60] + ("..." if len(title) > 60 else "")
    ax.set_title(short_title, fontsize=10, pad=20, fontweight="bold")

    plt.tight_layout()
    fig.savefig(save_path, dpi=DPI, bbox_inches="tight")
    plt.close(fig)


def scan_rule_filter_files(root):
    """扫描所有 rule_filter.json 文件"""
    results = []
    for dirpath, _, filenames in os.walk(root):
        if "rule_filter.json" in filenames:
            json_path = os.path.join(dirpath, "rule_filter.json")
            radar_path = os.path.join(dirpath, OUTPUT_FILE)
            results.append((json_path, radar_path, dirpath))
    return results


def run(force=False):
    papers = scan_rule_filter_files(PAPER_ROOT)

    if not papers:
        print("未找到任何 rule_filter.json 文件，请先运行 rule_filter.py")
        return

    print(f"找到 {len(papers)} 篇论文的 rule_filter.json\n")

    generated = 0
    skipped = 0
    failed = 0

    for i, (json_path, radar_path, dirpath) in enumerate(papers):
        tag = f"[{i+1}/{len(papers)}]"

        if os.path.exists(radar_path) and not force:
            skipped += 1
            continue

        try:
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            categories = list(data["categories"].keys())
            vector_score = data.get("vector_score", [])

            if not vector_score or len(categories) < 3:
                print(f"{tag} {os.path.basename(dirpath)[:50]}")
                print(f"  类别数 < 3，跳过\n")
                skipped += 1
                continue

            make_radar(
                categories,
                vector_score,
                data.get("title", ""),
                radar_path,
            )

            print(f"{tag} {os.path.basename(dirpath)[:50]}")
            print(f"  vector_score: {vector_score}")
            print(f"  [OK] 已保存 {radar_path}\n")
            generated += 1

        except Exception as e:
            print(f"{tag} {os.path.basename(dirpath)[:50]}")
            print(f"  [FAIL] {e}\n")
            failed += 1

    print("=" * 50)
    print(f"完成: 生成 {generated} | 跳过 {skipped} | 失败 {failed}")


def func():
    parser = argparse.ArgumentParser(description="论文雷达图生成")
    parser.add_argument(
        "--force",
        action="store_true",
        help="强制重新生成所有雷达图，覆盖已有的 radar.png",
    )
    args = parser.parse_args()
    run(force=args.force)
if __name__ == "__main__":
    func()
