import json
import random
import hashlib
from datetime import datetime
from fastapi import FastAPI, HTTPException
import redis.asyncio as redis

app = FastAPI(title="本地生活服务平台", description="本地生活服务平台后端（纯Redis版）")

# ========== Redis 连接 ==========
redis_client = None


@app.on_event("startup")
async def startup():
    global redis_client
    redis_client = await redis.from_url(
        "redis://localhost:6379/0",
        decode_responses=True
    )
    print("✅ Redis 连接成功")

    # 初始化布隆过滤器
    from app.bloom_filter import init_bloom
    init_bloom()
    print("✅ 布隆过滤器已初始化")

    # 初始化秒杀库存
    for voucher in mock_vouchers:
        await redis_client.set(f"seckill:stock:{voucher['id']}", voucher['stock'])
        await redis_client.delete(f"seckill:user:{voucher['id']}")
    print("✅ 秒杀库存已初始化")


@app.on_event("shutdown")
async def shutdown():
    if redis_client:
        await redis_client.close()
    print("✅ Redis 连接已关闭")


# ========== Mock 数据 ==========
mock_shops = [
    {"id": 1, "name": "海底捞火锅", "type": "火锅", "score": 4.8, "address": "朝阳区建国路88号",
     "phone": "010-12345678"},
    {"id": 2, "name": "星巴克咖啡", "type": "咖啡", "score": 4.5, "address": "朝阳区建国路89号",
     "phone": "010-12345679"},
    {"id": 3, "name": "麦当劳", "type": "快餐", "score": 4.3, "address": "朝阳区建国路90号", "phone": "010-12345680"},
]

mock_vouchers = [
    {"id": 1, "shop_id": 1, "name": "海底捞50元代金券", "price": 9.9, "value": 50, "stock": 100, "limit": 1},
    {"id": 2, "shop_id": 2, "name": "星巴克买一送一券", "price": 5.0, "value": 35, "stock": 50, "limit": 1},
]

orders = []
users = {1: {"id": 1, "name": "张三", "phone": "13812345678"}}
blog_id_counter = 1
blogs = []

# ========== Lua 脚本（秒杀）==========
SECILL_LUA_SCRIPT = """
local stock_key = KEYS[1]
local user_key = KEYS[2]
local user_id = ARGV[1]
local limit = tonumber(ARGV[2])

local user_buy_count = redis.call('scard', user_key)
if user_buy_count >= limit then
    return -1
end

local stock = redis.call('get', stock_key)
if not stock or tonumber(stock) <= 0 then
    return 0
end

redis.call('decr', stock_key)
redis.call('sadd', user_key, user_id)

return 1
"""


# ========== 用户模块 ==========
def generate_code() -> str:
    return f"{random.randint(100000, 999999)}"


@app.post("/api/user/code")
async def send_code(phone: str):
    if not phone or len(phone) != 11:
        raise HTTPException(status_code=400, detail="手机号格式错误")

    code = generate_code()
    await redis_client.setex(f"login:code:{phone}", 300, code)
    print(f"📱 验证码 {code} 已发送到 {phone}")
    return {"message": "验证码发送成功", "code": code}


@app.post("/api/user/login")
async def login(phone: str, code: str):
    saved_code = await redis_client.get(f"login:code:{phone}")
    if not saved_code or saved_code != code:
        raise HTTPException(status_code=401, detail="验证码错误")

    await redis_client.delete(f"login:code:{phone}")

    user_id = 1
    token = f"token_{user_id}_{phone}"
    await redis_client.setex(f"login:token:{token}", 30 * 24 * 3600, str(user_id))

    return {"message": "登录成功", "token": token, "user": {"id": user_id, "phone": phone, "name": "张三"}}


@app.get("/api/user/me")
async def get_current_user(token: str):
    user_id = await redis_client.get(f"login:token:{token}")
    if not user_id:
        raise HTTPException(status_code=401, detail="未登录")
    return {"id": int(user_id), "name": "张三", "phone": "138****0000"}


# ========== 商户模块 ==========
@app.get("/api/shop/list")
async def get_shop_list(type: str = None):
    cache_key = f"shop:list:{type if type else 'all'}"
    cached = await redis_client.get(cache_key)
    if cached:
        return json.loads(cached)

    if type:
        result = [s for s in mock_shops if s["type"] == type]
    else:
        result = mock_shops

    response = {"code": 200, "data": result, "total": len(result)}
    ttl = 600 + random.randint(0, 120)
    await redis_client.setex(cache_key, ttl, json.dumps(response))
    return response


@app.get("/api/shop/{shop_id}")
async def get_shop_detail(shop_id: int):
    cache_key = f"shop:detail:{shop_id}"
    cached = await redis_client.get(cache_key)
    if cached:
        if cached == "null":
            return {"code": 404, "message": "商户不存在"}
        return json.loads(cached)

    shop = next((s for s in mock_shops if s["id"] == shop_id), None)
    if not shop:
        await redis_client.setex(cache_key, 60, "null")
        return {"code": 404, "message": "商户不存在"}

    ttl = 1800 + random.randint(0, 300)
    response = {"code": 200, "data": shop}
    await redis_client.setex(cache_key, ttl, json.dumps(response))
    return response


# ========== 秒杀模块 ==========
@app.get("/api/voucher/list")
async def get_voucher_list():
    return {"code": 200, "data": mock_vouchers}


@app.get("/api/voucher/stock/{voucher_id}")
async def get_stock(voucher_id: int):
    stock = await redis_client.get(f"seckill:stock:{voucher_id}")
    return {"voucher_id": voucher_id, "stock": int(stock) if stock else 0}


@app.post("/api/voucher/seckill/{voucher_id}")
async def seckill(voucher_id: int, user_id: int = 1):
    voucher = next((v for v in mock_vouchers if v["id"] == voucher_id), None)
    if not voucher:
        return {"code": 404, "message": "优惠券不存在"}

    stock_key = f"seckill:stock:{voucher_id}"
    user_key = f"seckill:user:{voucher_id}"

    result = await redis_client.eval(SECILL_LUA_SCRIPT, 2, stock_key, user_key, str(user_id), str(voucher["limit"]))

    if result == 1:
        order_id = len(orders) + 1
        orders.append({"id": order_id, "user_id": user_id, "voucher_id": voucher_id})
        remaining = await redis_client.get(stock_key)
        return {"code": 200, "message": "抢购成功！", "order_id": order_id, "remaining_stock": int(remaining)}
    elif result == 0:
        return {"code": 400, "message": "库存不足"}
    else:
        return {"code": 400, "message": f"每人限购{voucher['limit']}张"}


# ========== 笔记模块 ==========
@app.post("/api/blog")
async def create_blog(title: str, content: str, images: str = "", user_id: int = 1):
    global blog_id_counter
    blog = {
        "id": blog_id_counter,
        "user_id": user_id,
        "user_name": users.get(user_id, {}).get("name", "用户"),
        "title": title,
        "content": content,
        "created_at": datetime.now().isoformat()
    }
    blogs.append(blog)
    blog_id_counter += 1
    return {"code": 200, "message": "发布成功", "data": blog}


@app.get("/api/blog/list")
async def get_blog_list(page: int = 1, size: int = 10):
    start = (page - 1) * size
    end = start + size
    result = sorted(blogs, key=lambda x: x["created_at"], reverse=True)[start:end]
    return {"code": 200, "data": result, "total": len(blogs)}


@app.put("/api/blog/like/{blog_id}")
async def like_blog(blog_id: int, user_id: int = 1):
    blog_key = f"blog:like:{blog_id}"
    is_liked = await redis_client.sismember(blog_key, str(user_id))

    if is_liked:
        await redis_client.srem(blog_key, str(user_id))
        return {"code": 200, "message": "已取消点赞", "liked": False}
    else:
        await redis_client.sadd(blog_key, str(user_id))
        return {"code": 200, "message": "点赞成功", "liked": True}


# ========== 关注模块 ==========
@app.post("/api/follow/{follow_id}")
async def follow_user(follow_id: int, user_id: int = 1):
    if follow_id == user_id:
        return {"code": 400, "message": "不能关注自己"}

    await redis_client.sadd(f"follow:{user_id}", str(follow_id))
    await redis_client.sadd(f"fan:{follow_id}", str(user_id))
    return {"code": 200, "message": "关注成功"}


@app.post("/api/unfollow/{follow_id}")
async def unfollow_user(follow_id: int, user_id: int = 1):
    await redis_client.srem(f"follow:{user_id}", str(follow_id))
    await redis_client.srem(f"fan:{follow_id}", str(user_id))
    return {"code": 200, "message": "已取消关注"}


@app.get("/api/follow/list")
async def get_follow_list(user_id: int = 1):
    follow_ids = await redis_client.smembers(f"follow:{user_id}")
    return {"code": 200, "data": [{"id": int(fid)} for fid in follow_ids], "total": len(follow_ids)}


@app.get("/api/follow/common/{other_id}")
async def get_common_follow(other_id: int, user_id: int = 1):
    common = await redis_client.sinter(f"follow:{user_id}", f"follow:{other_id}")
    return {"code": 200, "data": [{"id": int(cid)} for cid in common], "total": len(common)}


# ========== 签到模块 ==========
@app.post("/api/sign/in")
async def sign_in(user_id: int = 1):
    key = f"sign:{user_id}:{datetime.now().year}{datetime.now().month:02d}"
    day = datetime.now().day
    await redis_client.setbit(key, day - 1, 1)
    return {"code": 200, "message": "签到成功"}


@app.get("/api/sign/count")
async def get_sign_count(user_id: int = 1):
    key = f"sign:{user_id}:{datetime.now().year}{datetime.now().month:02d}"
    count = await redis_client.bitcount(key)
    return {"user_id": user_id, "sign_count": count, "month": datetime.now().strftime("%Y-%m")}


# ========== UV 统计 ==========
@app.post("/api/uv/visit")
async def record_visit(user_id: int = 1):
    key = f"uv:{datetime.now().strftime('%Y%m%d')}"
    await redis_client.pfadd(key, str(user_id))
    return {"code": 200, "message": "记录成功"}


@app.get("/api/uv/today")
async def get_today_uv():
    key = f"uv:{datetime.now().strftime('%Y%m%d')}"
    count = await redis_client.pfcount(key)
    return {"date": datetime.now().strftime("%Y-%m-%d"), "uv": count}


@app.get("/")
def root():
    return {"message": "本地生活服务平台 API 服务运行中", "version": "3.0"}