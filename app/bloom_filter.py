# app/bloom_filter.py - 纯内存版本
from pybloom_live import ScalableBloomFilter

# 全局布隆过滤器（只在内存中）
_bloom_filter = None

def init_bloom():
    """初始化布隆过滤器"""
    global _bloom_filter
    if _bloom_filter is None:
        _bloom_filter = ScalableBloomFilter(
            initial_capacity=100000,
            error_rate=0.001,
            mode=ScalableBloomFilter.SMALL_SET_GROWTH
        )
        # 添加已有商户ID（1-100）
        for shop_id in range(1, 101):
            _bloom_filter.add(str(shop_id))
        print(f"✅ 布隆过滤器已初始化，已添加 {len(_bloom_filter)} 个商户ID")
    return _bloom_filter

def check_shop_exists(shop_id: int) -> bool:
    """检查商户是否可能存在（False = 一定不存在）"""
    bf = init_bloom()
    return str(shop_id) in bf

def add_shop_to_bloom(shop_id: int):
    """添加新商户到布隆过滤器"""
    bf = init_bloom()
    bf.add(str(shop_id))
    print(f"✅ 商户 {shop_id} 已加入布隆过滤器")