import os
import csv
import glob
import time
import threading
from datetime import datetime
from typing import Callable, Dict, Any, Set, Optional

from ultralytics import YOLO
from sqlalchemy import text

from db import SessionLocal

# ===================== WS Clients =====================
_ws_clients: Set[Any] = set()

def ws_register(ws):
    _ws_clients.add(ws)

def ws_unregister(ws):
    if ws in _ws_clients:
        _ws_clients.remove(ws)

async def ws_broadcast(msg: Dict):
    dead = []
    for ws in list(_ws_clients):
        try:
            await ws.send_json(msg)
        except Exception:
            dead.append(ws)
    for ws in dead:
        ws_unregister(ws)

# ===================== Train Thread Control =====================
_train_thread: Optional[threading.Thread] = None
_stop_flag = False

def stop_train():
    """
    ⚠️ Ultralytics 训练本身不太好强制中断，这里实现为：
    - 停止 results.csv 监控推送
    - 发送 stop 日志
    """
    global _stop_flag
    _stop_flag = True

# ===================== Utils: find results.csv =====================
def _latest_results_csv(timeout_sec=120) -> str:
    """
    训练启动后，ultralytics 会在 backend/runs/.../ 生成 results.csv
    这里等待它出现（最多 timeout_sec 秒），并返回最新文件路径
    """
    start = time.time()
    while time.time() - start < timeout_sec:
        files = glob.glob("runs/**/results.csv", recursive=True)
        if files:
            files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
            return files[0]
        time.sleep(0.5)
    return ""

def _tail_csv_progress(results_csv: str, on_event: Callable[[Dict], None]):
    """
    读取 results.csv 追加行，推送 progress
    CSV 每行代表一个 epoch 的结果
    """
    global _stop_flag

    on_event({"type": "log", "msg": f"results.csv 监控启动：{results_csv}"})

    last_epoch = 0
    last_pos = 0

    while not _stop_flag:
        if not os.path.exists(results_csv):
            time.sleep(0.5)
            continue

        try:
            # 读取文件（避免重复解析整个文件）
            with open(results_csv, "r", encoding="utf-8") as f:
                f.seek(last_pos)
                chunk = f.read()
                last_pos = f.tell()

            if not chunk.strip():
                time.sleep(0.5)
                continue

            # 拼接成可读行
            lines = chunk.strip().splitlines()
            # results.csv 第一行是表头，之后是数据
            # 但我们可能从中间开始读，所以要只处理数据行
            for line in lines:
                if line.lower().startswith("epoch"):
                    continue
                cols = [c.strip() for c in line.split(",")]
                if not cols or not cols[0].isdigit():
                    continue

                epoch = int(cols[0])
                if epoch <= last_epoch:
                    continue
                last_epoch = epoch

                # ✅ YOLOv8 results.csv 字段可能随版本略变，这里按常见列名做兼容
                # 常见列示例：
                # epoch, time, train/box_loss, train/cls_loss, train/dfl_loss, metrics/precision(B), metrics/recall(B), metrics/mAP50(B), metrics/mAP50-95(B), val/box_loss, ...
                # 我们用 csv.DictReader 更稳：需要完整文件头，所以这里“重新读一次全文件”解析最后一行（成本很小）
                with open(results_csv, "r", encoding="utf-8") as f2:
                    reader = csv.DictReader(f2)
                    rows = list(reader)
                    if not rows:
                        continue
                    r = rows[-1]

                def num(key, default=0.0):
                    try:
                        return float(r.get(key, default) or default)
                    except Exception:
                        return float(default)

                # 这里取几个核心指标
                loss_box = num("train/box_loss")
                loss_cls = num("train/cls_loss")
                loss_dfl = num("train/dfl_loss")
                loss = loss_box + loss_cls + loss_dfl

                precision = num("metrics/precision(B)")
                recall = num("metrics/recall(B)")
                map50 = num("metrics/mAP50(B)")
                map5095 = num("metrics/mAP50-95(B)")
                f1 = (2 * precision * recall) / (precision + recall + 1e-6)

                on_event({
                    "type": "progress",
                    "epoch": epoch,
                    "loss": round(loss, 6),
                    "map": round(map50, 6),
                    "map5095": round(map5095, 6),
                    "precision": round(precision, 6),
                    "recall": round(recall, 6),
                    "f1": round(f1, 6),
                })

        except Exception as e:
            on_event({"type": "log", "msg": f"results.csv 读取异常：{repr(e)}"})
            time.sleep(1)

    on_event({"type": "log", "msg": "results.csv 监控停止"})

# ===================== Save final result to MySQL =====================
def _save_train_to_db(params: Dict, final_metrics: Dict):
    """
    保存最终指标到 train_result 表
    """
    # 尝试从 final_metrics（results.results_dict）里取值，不存在就给 0
    def g(k, default=0.0):
        try:
            return float(final_metrics.get(k, default) or default)
        except Exception:
            return float(default)

    # ultralytics 的 results_dict key 可能类似：
    # metrics/mAP50(B) etc
    map50 = g("metrics/mAP50(B)", 0)
    precision = g("metrics/precision(B)", 0)
    recall = g("metrics/recall(B)", 0)

    # loss：results_dict 通常没有 train loss 总和，这里先用 0（你也可改成最后一个 progress 传来）
    loss = g("metrics/loss", 0)
    f1 = (2 * precision * recall) / (precision + recall + 1e-6)

    duration = float(params.get("duration", 0))
    fps = float(params.get("fps", 0))

    db = SessionLocal()
    db.execute(text("""
        INSERT INTO train_result(model, epochs, loss, map, precision_val, recall_val, f1, fps, duration, train_time)
        VALUES(:model,:epochs,:loss,:map,:p,:r,:f1,:fps,:dur,NOW())
    """), {
        "model": params.get("model", "yolov8n"),
        "epochs": int(params.get("epochs", 0)),
        "loss": loss,
        "map": map50,
        "p": precision,
        "r": recall,
        "f1": f1,
        "fps": fps,
        "dur": duration,
    })
    db.commit()
    db.close()

# ===================== Public: start_train_in_thread =====================
def start_train_in_thread(params: Dict, on_event: Callable[[Dict], None]):
    """
    训练入口：
    - 开始 YOLO train
    - 等待 results.csv 出现
    - 监控 results.csv 推送 progress
    - 训练结束写入 MySQL
    """
    global _train_thread, _stop_flag
    if _train_thread and _train_thread.is_alive():
        on_event({"type": "log", "msg": "训练已在进行中"})
        return

    _stop_flag = False

    def runner():
        global _stop_flag
        t0 = time.time()

        try:
            model_name = params.get("model", "yolov8n")
            data_yaml = params.get("data_yaml", "datasets/data.yml")
            epochs = int(params.get("epochs", 50))
            batch = int(params.get("batch", 16))
            imgsz = int(params.get("imgsz", 640))
            lr = float(params.get("lr", 0.01))

            on_event({"type": "log", "msg": f"Start training: model={model_name}, epochs={epochs}, batch={batch}, imgsz={imgsz}, lr={lr}"})

            yolo = YOLO(f"{model_name}.pt")

            # 1) 启动 results.csv 监控线程（稍后等文件出现）
            results_csv = ""
            watcher_thread = None

            def start_watcher():
                nonlocal results_csv, watcher_thread
                results_csv = _latest_results_csv(timeout_sec=120)
                if not results_csv:
                    on_event({"type": "log", "msg": "未找到 results.csv（请确认 runs 目录生成）"})
                    return
                watcher_thread = threading.Thread(
                    target=_tail_csv_progress,
                    args=(results_csv, on_event),
                    daemon=True
                )
                watcher_thread.start()

            # 提前启动 watcher（它会等待文件出现）
            watcher_thread = threading.Thread(target=start_watcher, daemon=True)
            watcher_thread.start()

            # 2) 正式训练
            results = yolo.train(
                data=data_yaml,
                epochs=epochs,
                batch=batch,
                imgsz=imgsz,
                lr0=lr
            )

            duration = round(time.time() - t0, 2)
            params["duration"] = duration

            # 3) 停止 watcher
            _stop_flag = True
            time.sleep(1)

            # 4) 保存结果到 MySQL
            rd = getattr(results, "results_dict", {}) or {}
            try:
                _save_train_to_db(params, rd)
                on_event({"type": "log", "msg": "训练结果已写入 MySQL(train_result)"})
            except Exception as e:
                on_event({"type": "log", "msg": f"MySQL 写入失败：{repr(e)}"})

            on_event({"type": "done", "results": rd, "duration": duration})

        except Exception as e:
            _stop_flag = True
            on_event({"type": "error", "msg": repr(e)})

    _train_thread = threading.Thread(target=runner, daemon=True)
    _train_thread.start()
