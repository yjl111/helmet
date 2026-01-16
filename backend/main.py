# backend/main.py
import os
import io
import cv2
import numpy as np
from PIL import Image
from datetime import datetime
import asyncio

from fastapi import (
    FastAPI,
    WebSocket,
    WebSocketDisconnect,
    Depends,
    HTTPException,
    UploadFile,
    File,
    Query,
)

from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from contextlib import asynccontextmanager

from db import SessionLocal
from auth import (
    hash_password,
    verify_password,
    create_access_token,
    require_admin,
    verify_ws_token,
)

from train import (
    start_train_in_thread,
    stop_train,
    ws_register,
    ws_unregister,
    ws_broadcast,
)

EVENT_LOOP = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期事件处理"""
    global EVENT_LOOP
    EVENT_LOOP = asyncio.get_running_loop()
    print("✅ EVENT_LOOP captured")
    yield
    # 清理代码（如果需要）可以在这里添加


app = FastAPI(title="Helmet/Vest System (Final, JWT)", lifespan=lifespan)

# ===================== CORS =====================
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],  # 允许 Authorization
)

# ===================== Static uploads =====================
os.makedirs("uploads", exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

@app.get("/")
def root():
    return {"msg": "Backend running"}

# ===================== DB health check =====================
@app.get("/health/db")
def health_db():
    """用于确认：后端是否能连上数据库。"""
    db = SessionLocal()
    try:
        now = db.execute(text("SELECT NOW() AS now")).fetchone()
        return {"ok": True, "now": str(now._mapping["now"]) if now else None}
    except Exception as e:
        raise HTTPException(500, f"DB connection failed: {repr(e)}")
    finally:
        db.close()

# ===================== Auth =====================
@app.post("/auth/register")
def register(payload: dict):
    """注册：写入 users，并直接返回 token（前端可直接登录）。"""
    username = (payload.get("username") or "").strip()
    password = (payload.get("password") or "").strip()
    if not username or not password:
        raise HTTPException(400, "username/password required")

    db = SessionLocal()
    try:
        exists = db.execute(
            text("SELECT id FROM users WHERE username=:u"),
            {"u": username},
        ).fetchone()
        if exists:
            raise HTTPException(400, "username exists")

        # 默认角色 user（如果你毕设希望默认 admin，就把 'user' 改成 'admin'）
        db.execute(
            text("INSERT INTO users(username, password_hash, role) VALUES(:u,:p,:r)"),
            {"u": username, "p": hash_password(password), "r": "user"},
        )
        db.commit()

        token = create_access_token({"sub": username, "role": "user"})
        return {"msg": "ok", "access_token": token, "token_type": "bearer"}
    finally:
        db.close()

@app.post("/auth/login")
def login(payload: dict):
    username = (payload.get("username") or "").strip()
    password = (payload.get("password") or "").strip()

    db = SessionLocal()
    try:
        row = db.execute(
            text("SELECT id, username, password_hash, role FROM users WHERE username=:u"),
            {"u": username},
        ).fetchone()
        if not row:
            raise HTTPException(401, "invalid credentials")

        row = dict(row._mapping)
        if not verify_password(password, row["password_hash"]):
            raise HTTPException(401, "invalid credentials")

        token = create_access_token({"sub": row["username"], "role": row["role"]})
        return {"access_token": token, "token_type": "bearer"}
    finally:
        db.close()

@app.get("/user/me")
def user_me(user=Depends(require_admin)):
    """用户信息界面用：拿到当前登录用户。"""
    return user

# ===================== Train + WebSocket (JWT) =====================

@app.post("/train/start")
def api_train_start(params: dict, user=Depends(require_admin)):
    """启动训练（后台线程执行），训练过程通过 WS 推送：/ws/train"""

    def on_event(evt: dict):
        try:
            if EVENT_LOOP is not None:
                asyncio.run_coroutine_threadsafe(ws_broadcast(evt), EVENT_LOOP)
            else:
                asyncio.run(ws_broadcast(evt))
        except Exception as e:
            print("WS broadcast error:", repr(e), "evt=", evt)

    start_train_in_thread(params, on_event=on_event)
    return {"msg": "training started"}

@app.post("/train/stop")
def api_train_stop(user=Depends(require_admin)):
    stop_train()
    return {"msg": "stop requested"}

@app.get("/train/history")
def api_train_history(user=Depends(require_admin)):
    db = SessionLocal()
    try:
        res = db.execute(text("SELECT * FROM train_result ORDER BY id DESC"))
        return [dict(r._mapping) for r in res]
    finally:
        db.close()

@app.websocket("/ws/train")
async def ws_train(ws: WebSocket):
    token = ws.query_params.get("token", "")
    if not token:
        await ws.close(code=1008)
        return

    try:
        verify_ws_token(token)
    except Exception:
        await ws.close(code=1008)
        return

    await ws.accept()
    ws_register(ws)

    try:
        while True:
            # 前端不一定会发消息，但 Starlette 需要 await receive 才能保持连接
            await ws.receive_text()
    except WebSocketDisconnect:
        ws_unregister(ws)
    except Exception:
        ws_unregister(ws)

# ===================== Detect (Image / Video) =====================
_yolo_model = None


def get_yolo():
    """懒加载 YOLO，避免启动卡死。"""
    global _yolo_model
    if _yolo_model is None:
        from ultralytics import YOLO

        weight_path = os.path.join("weights", "best.pt")
        if not os.path.exists(weight_path):
            raise RuntimeError(f"weights not found: {weight_path}")
        _yolo_model = YOLO(weight_path)
    return _yolo_model


def decode_image_bytes(content: bytes):
    img = cv2.imdecode(np.frombuffer(content, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        pil = Image.open(io.BytesIO(content)).convert("RGB")
        img = cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
    return img


def infer_one_frame(model, frame_bgr, conf=0.25):
    """通用推理：关键字匹配 helmet/vest（不依赖固定类别名）。"""
    res = model.predict(frame_bgr, conf=conf, verbose=False)[0]
    names = res.names

    helmet_ok = 0
    vest_ok = 0

    helmet_keywords = ["helmet", "hardhat", "hat", "safety_helmet"]
    vest_keywords = ["vest", "reflective", "reflective_vest", "safety_vest"]

    cls_names = []
    if res.boxes is not None and len(res.boxes) > 0:
        cls_ids = res.boxes.cls.cpu().numpy().astype(int).tolist()
        cls_names = [str(names[i]).lower() for i in cls_ids]

    for n in cls_names:
        if any(k in n for k in helmet_keywords):
            helmet_ok = 1
        if any(k in n for k in vest_keywords):
            vest_ok = 1

    violation = []
    if helmet_ok == 0:
        violation.append("未戴安全帽")
    if vest_ok == 0:
        violation.append("未穿反光衣")

    result = "合规" if (helmet_ok == 1 and vest_ok == 1) else "违规"
    violation_type = "+".join(violation) if violation else "无"

    plot_img = res.plot()  # numpy BGR
    return {
        "result": result,
        "helmet_ok": helmet_ok,
        "vest_ok": vest_ok,
        "violation_type": violation_type,
        "plot_frame": plot_img,
    }


@app.post("/detect/image")
async def detect_image(file: UploadFile = File(...), user=Depends(require_admin)):
    try:
        content = await file.read()
        ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

        raw_path = os.path.join("uploads", f"raw_{ts}.jpg")
        with open(raw_path, "wb") as f:
            f.write(content)

        img = decode_image_bytes(content)
        model = get_yolo()
        out = infer_one_frame(model, img, conf=0.25)

        anno_path = os.path.join("uploads", f"anno_{ts}.jpg")
        cv2.imwrite(anno_path, out["plot_frame"])

        db = SessionLocal()
        try:
            db.execute(
                text(
                    """
                    INSERT INTO detect_record(image_path, raw_path, media_type, helmet_ok, vest_ok, result, violation_type, created_at, user_id)
                    VALUES (:image_path, :raw_path, :media_type, :helmet_ok, :vest_ok, :result, :violation_type, NOW(), :user_id)
                    """
                ),
                {
                    "image_path": f"/uploads/anno_{ts}.jpg",
                    "raw_path": f"/uploads/raw_{ts}.jpg",
                    "media_type": "image",
                    "helmet_ok": out["helmet_ok"],
                    "vest_ok": out["vest_ok"],
                    "result": out["result"],
                    "violation_type": out["violation_type"],
                    "user_id": user["id"],
                },
            )
            db.commit()
        finally:
            db.close()

        return {
            "media_type": "image",
            "result": out["result"],
            "helmet_ok": out["helmet_ok"],
            "vest_ok": out["vest_ok"],
            "violation_type": out["violation_type"],
            "raw_url": f"http://127.0.0.1:8000/uploads/raw_{ts}.jpg",
            "result_url": f"http://127.0.0.1:8000/uploads/anno_{ts}.jpg",
        }

    except Exception as e:
        print("DETECT IMAGE ERROR:", repr(e))
        raise HTTPException(500, f"detect failed: {repr(e)}")


@app.post("/detect/video")
async def detect_video(file: UploadFile = File(...), user=Depends(require_admin)):
    """视频检测：保存原视频 + 输出标注视频，并入库。"""
    try:
        content = await file.read()
        ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

        raw_video_path = os.path.join("uploads", f"raw_{ts}.mp4")
        with open(raw_video_path, "wb") as f:
            f.write(content)

        cap = cv2.VideoCapture(raw_video_path)
        if not cap.isOpened():
            raise HTTPException(400, "Invalid video file")

        fps = cap.get(cv2.CAP_PROP_FPS) or 25
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 640)
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 480)

        result_video_path = os.path.join("uploads", f"anno_{ts}.mp4")
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(result_video_path, fourcc, fps, (w, h))

        model = get_yolo()

        stride = 10  # 每 10 帧检测一次（加速）
        frame_idx = 0
        helmet_ok_all = 1
        vest_ok_all = 1

        while True:
            ok, frame = cap.read()
            if not ok:
                break

            if frame_idx % stride == 0:
                out = infer_one_frame(model, frame, conf=0.25)
                plot = out["plot_frame"]
                helmet_ok_all = min(helmet_ok_all, out["helmet_ok"])
                vest_ok_all = min(vest_ok_all, out["vest_ok"])
            else:
                plot = frame

            writer.write(plot)
            frame_idx += 1

        cap.release()
        writer.release()

        violation = []
        if helmet_ok_all == 0:
            violation.append("未戴安全帽")
        if vest_ok_all == 0:
            violation.append("未穿反光衣")

        result = "合规" if (helmet_ok_all == 1 and vest_ok_all == 1) else "违规"
        violation_type = "+".join(violation) if violation else "无"

        db = SessionLocal()
        try:
            db.execute(
                text(
                    """
                    INSERT INTO detect_record(image_path, raw_path, media_type, helmet_ok, vest_ok, result, violation_type, created_at, user_id)
                    VALUES (:image_path, :raw_path, :media_type, :helmet_ok, :vest_ok, :result, :violation_type, NOW(), :user_id)
                    """
                ),
                {
                    "image_path": f"/uploads/anno_{ts}.mp4",
                    "raw_path": f"/uploads/raw_{ts}.mp4",
                    "media_type": "video",
                    "helmet_ok": helmet_ok_all,
                    "vest_ok": vest_ok_all,
                    "result": result,
                    "violation_type": violation_type,
                    "user_id": user["id"],
                },
            )
            db.commit()
        finally:
            db.close()

        return {
            "media_type": "video",
            "result": result,
            "helmet_ok": helmet_ok_all,
            "vest_ok": vest_ok_all,
            "violation_type": violation_type,
            "raw_url": f"http://127.0.0.1:8000/uploads/raw_{ts}.mp4",
            "result_url": f"http://127.0.0.1:8000/uploads/anno_{ts}.mp4",
        }

    except Exception as e:
        print("DETECT VIDEO ERROR:", repr(e))
        raise HTTPException(500, f"detect failed: {repr(e)}")


@app.get("/detect/recent")
def detect_recent(limit: int = 20, user=Depends(require_admin)):
    db = SessionLocal()
    try:
        rows = db.execute(
            text(
                """
                SELECT id,
                       image_path,
                       raw_path,
                       media_type,
                       helmet_ok, vest_ok, result, violation_type,
                       DATE_FORMAT(created_at, '%Y-%m-%d %H:%i:%s') AS created_at
                FROM detect_record
                ORDER BY id DESC
                LIMIT :lim
                """
            ),
            {"lim": limit},
        ).fetchall()
        return [dict(r._mapping) for r in rows]
    finally:
        db.close()

# ===================== Stats APIs =====================
@app.get("/stats/detection")
def detection_stats(days: int = Query(7, ge=1, le=365), user=Depends(require_admin)):
    db = SessionLocal()
    try:
        row = db.execute(
            text(
                """
                SELECT
                  COUNT(*) AS total,
                  SUM(CASE WHEN result='合规' THEN 1 ELSE 0 END) AS ok_cnt,
                  SUM(CASE WHEN result='违规' THEN 1 ELSE 0 END) AS bad_cnt,
                  SUM(CASE WHEN helmet_ok=0 THEN 1 ELSE 0 END) AS helmet_bad,
                  SUM(CASE WHEN vest_ok=0 THEN 1 ELSE 0 END) AS vest_bad
                FROM detect_record
                WHERE created_at >= (NOW() - INTERVAL :d DAY)
                """
            ),
            {"d": days},
        ).fetchone()

        data = dict(row._mapping) if row else {}
        total = int(data.get("total") or 0)
        ok_cnt = int(data.get("ok_cnt") or 0)
        data["ok_rate"] = round(ok_cnt / total, 4) if total else 0
        return data
    finally:
        db.close()


@app.get("/stats/detection/trend")
def detection_trend(days: int = Query(7, ge=1, le=365), user=Depends(require_admin)):
    db = SessionLocal()
    try:
        rows = db.execute(
            text(
                """
                SELECT DATE(created_at) AS d,
                       COUNT(*) AS total,
                       SUM(CASE WHEN result='合规' THEN 1 ELSE 0 END) AS ok_cnt,
                       SUM(CASE WHEN result='违规' THEN 1 ELSE 0 END) AS bad_cnt
                FROM detect_record
                WHERE created_at >= (NOW() - INTERVAL :d DAY)
                GROUP BY DATE(created_at)
                ORDER BY d ASC
                """
            ),
            {"d": days},
        ).fetchall()

        out = []
        for r in rows:
            m = dict(r._mapping)
            total = int(m["total"] or 0)
            ok = int(m["ok_cnt"] or 0)
            m["ok_rate"] = round(ok / total, 4) if total else 0
            m["d"] = str(m["d"])
            out.append(m)
        return out
    finally:
        db.close()


@app.get("/stats/violations/top")
def violations_top(
    days: int = Query(7, ge=1, le=365),
    topn: int = Query(5, ge=1, le=20),
    user=Depends(require_admin),
):
    db = SessionLocal()
    try:
        rows = db.execute(
            text(
                """
                SELECT violation_type, COUNT(*) AS cnt
                FROM detect_record
                WHERE created_at >= (NOW() - INTERVAL :d DAY)
                  AND result='违规'
                GROUP BY violation_type
                ORDER BY cnt DESC
                LIMIT :topn
                """
            ),
            {"d": days, "topn": topn},
        ).fetchall()
        return [dict(r._mapping) for r in rows]
    finally:
        db.close()

# ===================== Dataset Upload (JWT) =====================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATASET_DIR = os.path.join(BASE_DIR, "datasets")
TRAIN_IMG_DIR = os.path.join(DATASET_DIR, "images", "train")
VAL_IMG_DIR = os.path.join(DATASET_DIR, "images", "val")
os.makedirs(TRAIN_IMG_DIR, exist_ok=True)
os.makedirs(VAL_IMG_DIR, exist_ok=True)


@app.get("/dataset/yaml_status")
def yaml_status(user=Depends(require_admin)):
    path = os.path.join(DATASET_DIR, "data.yml")
    return {"exists": os.path.exists(path), "path": "datasets/data.yml"}


@app.post("/dataset/upload_yaml")
async def upload_dataset_yaml(file: UploadFile = File(...), user=Depends(require_admin)):
    if not (file.filename or "").lower().endswith((".yml", ".yaml")):
        raise HTTPException(400, "Please upload a .yml/.yaml file")

    save_path = os.path.join(DATASET_DIR, "data.yml")
    content = await file.read()
    with open(save_path, "wb") as f:
        f.write(content)

    return {"msg": "ok", "data_yaml": "datasets/data.yml", "saved_as": save_path}


@app.post("/dataset/upload_images")
async def upload_dataset_images(
    files: list[UploadFile] = File(...),
    split: str = Query("train", pattern="^(train|val)$"),
    user=Depends(require_admin),
):
    target_dir = TRAIN_IMG_DIR if split == "train" else VAL_IMG_DIR
    saved_count = 0
    skipped = 0

    for f in files:
        name = (f.filename or "").strip()
        if not name:
            skipped += 1
            continue

        ext = os.path.splitext(name)[1].lower()
        if ext not in [".jpg", ".jpeg", ".png", ".bmp", ".webp"]:
            skipped += 1
            continue

        safe_name = os.path.basename(name)
        save_path = os.path.join(target_dir, safe_name)
        with open(save_path, "wb") as out:
            out.write(await f.read())
        saved_count += 1

    return {"msg": "ok", "split": split, "saved_count": saved_count, "skipped": skipped}


@app.get("/dataset/list")
def list_dataset_files(
    split: str = Query("train", pattern="^(train|val)$"),
    user=Depends(require_admin),
):
    target_dir = TRAIN_IMG_DIR if split == "train" else VAL_IMG_DIR
    if not os.path.exists(target_dir):
        return []

    items = []
    for fn in os.listdir(target_dir):
        path = os.path.join(target_dir, fn)
        if os.path.isfile(path):
            items.append({"name": fn, "size": os.path.getsize(path), "split": split})

    items.sort(key=lambda x: x["name"], reverse=True)
    return items


@app.delete("/dataset/delete")
def delete_dataset_file(
    filename: str = Query(...),
    split: str = Query("train", pattern="^(train|val)$"),
    user=Depends(require_admin),
):
    target_dir = TRAIN_IMG_DIR if split == "train" else VAL_IMG_DIR
    safe_name = os.path.basename(filename)
    path = os.path.join(target_dir, safe_name)
    if not os.path.exists(path):
        raise HTTPException(404, "file not found")
    os.remove(path)
    return {"msg": "deleted", "name": safe_name, "split": split}


@app.delete("/dataset/clear")
def clear_dataset(
    split: str = Query("train", pattern="^(train|val)$"),
    user=Depends(require_admin),
):
    target_dir = TRAIN_IMG_DIR if split == "train" else VAL_IMG_DIR
    if not os.path.exists(target_dir):
        return {"msg": "ok", "deleted": 0}

    cnt = 0
    for fn in os.listdir(target_dir):
        path = os.path.join(target_dir, fn)
        if os.path.isfile(path):
            os.remove(path)
            cnt += 1
    return {"msg": "ok", "split": split, "deleted": cnt}

# ===================== Debug =====================
@app.get("/debug/routes")
def debug_routes():
    return [str(r.path) for r in app.router.routes]

@app.get("/debug/me")
def debug_me(user=Depends(require_admin)):
    return user

@app.get("/debug/model_names")
def debug_model_names(user=Depends(require_admin)):
    model = get_yolo()
    return model.names
