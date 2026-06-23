import requests
import base64
import os

# ========= 配置区（和你现有代码保持一致）=========
ES_HOST = "http://192.168.32.103:9388"
IMAGE_SAVE_DIR = "/data/es_img_export"  # 图片保存路径
IMG_FIELD = "cover_img"
# ==============================================

# 创建图片存储文件夹
os.makedirs(IMAGE_SAVE_DIR, exist_ok=True)

def is_base64_img(s: str) -> bool:
    """判断字符串是否为图片Base64编码"""
    if not isinstance(s, str) or len(s) < 100:
        return False
    # 常见图片base64头部标识
    img_prefix = ("/9j/", "iVBORw", "R0lGOD", "SUkqNA")
    return s.lstrip().startswith(img_prefix)

def is_url(s: str) -> bool:
    """判断是否为网络图片链接"""
    if not isinstance(s, str):
        return False
    return s.startswith(("http://", "https://"))

def extract_and_save_img(index_name: str, doc_id: str, img_content: str):
    """自动兼容URL/Base64，处理图片"""
    img_content = img_content.strip()
    if not img_content:
        return "empty"

    # 场景1：网络URL图片
    if is_url(img_content):
        print(f"【URL图片】索引:{index_name} 文档ID:{doc_id} 链接：{img_content}")
        return "url"

    # 场景2：Base64编码图片，解码保存
    if is_base64_img(img_content):
        save_name = f"{index_name}_{doc_id}.jpg"
        save_path = os.path.join(IMAGE_SAVE_DIR, save_name)
        try:
            img_bytes = base64.b64decode(img_content)
            with open(save_path, "wb") as f:
                f.write(img_bytes)
            print(f"【Base64图片】已保存 → {save_path}")
            return "base64"
        except Exception as e:
            print(f"解码失败 {index_name}/{doc_id}: {str(e)}")
            return "decode_err"

    # 既不是URL也不是图片Base64
    print(f"【无效图片内容】{index_name}/{doc_id} 内容：{img_content[:60]}...")
    return "unknown"

def query_index_all_img(index_name: str):
    """查询单个索引所有带图片的文档"""
    print(f"\n===== 开始检索索引：{index_name} =====")
    # ES查询条件：只返回cover_img非空文档，只提取图片字段
    payload = {
        "_source": [IMG_FIELD],
        "size": 100,
        "query": {
            "bool": {
                "must": [
                    {"exists": {"field": IMG_FIELD}},
                    {"regexp": {IMG_FIELD: ".+"}}
                ]
            }
        },
        "scroll": "3m"
    }
    resp = requests.get(f"{ES_HOST}/{index_name}/_search", json=payload, timeout=30)
    data = resp.json()
    scroll_id = data["_scroll_id"]
    hit_list = data["hits"]["hits"]
    total_handle = 0

    while hit_list:
        for hit in hit_list:
            doc_id = hit["_id"]
            img_str = hit["_source"].get(IMG_FIELD, "")
            res_type = extract_and_save_img(index_name, doc_id, img_str)
            if res_type in ("url", "base64"):
                total_handle += 1
        # 滚动翻页读取下一批
        scroll_req = {"scroll_id": scroll_id, "scroll": "3m"}
        scroll_resp = requests.post(f"{ES_HOST}/_search/scroll", json=scroll_req, timeout=30)
        hit_list = scroll_resp.json()["hits"]["hits"]

    print(f"索引 {index_name} 处理完成，有效图片总数：{total_handle}")

def get_all_target_indexes():
    """获取所有linfeng_xinda_前缀的业务索引，过滤系统索引"""
    resp = requests.get(f"{ES_HOST}/_cat/indices?v&format=json", timeout=30)
    all_indices = resp.json()
    target_index = []
    for idx_info in all_indices:
        idx_name = idx_info["index"]
        # 筛选业务索引，跳过系统索引.开头
        if idx_name.startswith("linfeng_xinda_") and not idx_name.startswith("."):
            target_index.append(idx_name)
    return target_index

# ===================== 两种运行模式 =====================
if __name__ == "__main__":
    # 模式1：只查询单个索引（你当前测试的索引）
    query_index_all_img("linfeng_xinda_254")

    # 模式2：批量遍历所有linfeng_xinda_*索引，取消下面注释即可运行
    # all_idx = get_all_target_indexes()
    # print(f"共找到{len(all_idx)}个业务索引，开始批量检索图片")
    # for idx in all_idx:
    #     query_index_all_img(idx)
