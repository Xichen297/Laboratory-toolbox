# from main import func as get_papers
from main_today import func as get_papers # 仅获取今天的
from paper_dedup.run_db_dedup import func as dedup_papers
from grobid_process import func as get_paper_md_xml
from my_function import *
from LLM_API import func as paper_analysis
from rule_filter import func as rule_filt
# from radar_chart import func as get_radar
from get_final_label import func as get_final_label
from raw_fix import func as fix_raw_json_data
from get_embedding import func as get_embeddings

"""
全流程自动化从爬取到分析脚本
"""

# ============================
# API Key 配置（两种方式互不干扰）
# ============================
# 方式一：在下方填入 API Key，会覆盖各原生文件（LLM_API.py / final_label.py）内的 default_API。
# 方式二：保持空字符串 ""（放空态），自动使用各原生文件内定义的 default_API。
LLM_API_KEY = ""

def func():
    get_papers() # 头部 import 可改为是否仅获取今天的
    dedup_papers() # 实体归一化/去重：多源同一论文归并到同一实体，写回 dedup_paper_id（get_papers 之后、build_cite_and_ref 之前）
    build_cite_and_ref() # 根据本地的paper.db文件建立 cite : paper : ref 关系网 （该项作为扩展项单独列出，可删除）
    get_paper_md_xml()
    paper_analysis(API=LLM_API_KEY)     # 根据已有论文进行论文分析
    fix_raw_json_data()  # 检查并修复错误格式json
    check_database()
    rule_filt()
    ### # get_radar()
    get_final_label(API=LLM_API_KEY)
    get_embeddings()
    

    


if __name__=='__main__':
    func()