"""Local moteus controller + MJ5208 motor simulation and full-rate replay."""
import csv
from contextlib import closing
from datetime import datetime, timezone
import hashlib
from io import StringIO
import json
from pathlib import Path
import struct
import subprocess
from threading import BoundedSemaphore
from uuid import uuid4
import zlib

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field

from backend.storage import RunStore

RUNNER = Path(__file__).resolve().parents[2] / "simulation/native/moteus_sim.exe"
FRAME = struct.Struct("<6f")
COLUMNS = ("position_deg", "encoder_deg", "rpm", "id_a", "iq_a", "torque_nm")
CAPACITY = BoundedSemaphore(2)
LOAD_START, LOAD_END = 12000, 18000


class MotorPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    target_deg: float = Field(ge=1, le=90)
    kp: float = Field(ge=0.5, le=16)
    kd: float = Field(ge=0.005, le=0.3)
    inertia: float = Field(ge=1, le=10)
    load_nm: float = Field(ge=0, le=0.2)


def run_native(args, expected_bytes, mode_error):
    try:
        with CAPACITY:
            digest = hashlib.sha256(RUNNER.read_bytes()).hexdigest()
            proc = subprocess.run([str(RUNNER), *map(str, args)], timeout=5,
                                  capture_output=True, stdin=subprocess.DEVNULL,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise HTTPException(503, "无法启动电机仿真或计算超时，请检查 moteus_sim.exe") from exc
    if proc.returncode == 4:
        raise HTTPException(422, mode_error)
    raw = proc.stdout
    if proc.returncode or len(raw) != expected_bytes:
        raise HTTPException(500, f"仿真数据不完整，程序返回 {proc.returncode}")
    return digest, raw


def simulate(plan):
    args = [plan.target_deg, plan.kp, plan.kd, plan.inertia, plan.load_nm]
    digest, raw = run_native(args, 30001 * FRAME.size, "控制器退出位置模式，请降低增益或减小负载")
    target = plan.target_deg
    peak = peak_iq = peak_rpm = deviation = error_sum = tail = 0.0
    for tick, (pos, _, rpm, _, iq, _) in enumerate(FRAME.iter_unpack(raw)):
        if tick < LOAD_START:
            peak = max(peak, pos)
        elif tick < LOAD_END:
            deviation = max(deviation, abs(pos - target))
        peak_iq = max(peak_iq, abs(iq))
        peak_rpm = max(peak_rpm, abs(rpm))
        error_sum += abs(pos - target)
        if tick >= 27000:
            tail = max(tail, abs(pos - target))
    return {
        "id": uuid4().hex, "created_utc": datetime.now(timezone.utc).isoformat(),
        "source": "firmware_sim", "runner_sha256": digest, "parameters": plan.model_dump(),
        "metrics": {"overshoot_pct": max(0, (peak / target - 1) * 100),
                    "peak_iq": peak_iq, "peak_rpm": peak_rpm, "deviation_deg": deviation,
                    "mae_deg": error_sum / 30001, "tail_error_deg": tail},
    }, raw


def plot(summary, raw):
    # Keep the full-rate BLOB for CSV. Preview one frame out of every ten.
    rows = [FRAME.unpack_from(raw, tick * FRAME.size) for tick in range(0, 30001, 10)]
    return {**summary, **dict(zip(COLUMNS, zip(*rows)))}


def motor_router(store: RunStore):
    router = APIRouter(prefix="/api/motor")
    with closing(store.connect()) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS motor_runs (
            id TEXT PRIMARY KEY, created_utc TEXT, summary TEXT, samples BLOB)""")

    def read(run_id):
        with closing(store.connect()) as db:
            row = db.execute("SELECT summary,samples FROM motor_runs WHERE id=?", (run_id,)).fetchone()
        if not row:
            raise HTTPException(404, "未找到电机实验")
        return json.loads(row[0]), zlib.decompress(row[1])

    @router.post("/preview")
    def preview(plan: MotorPlan):
        return plot(*simulate(plan))

    @router.post("/search")
    def search(plan: MotorPlan, max_iq: float = 4, max_overshoot: float = 10):
        if not (0 < max_iq <= 100 and 0 <= max_overshoot <= 100):
            raise HTTPException(422, "请检查峰值电流和超调上限")
        gains = {plan.kp, max(0.5, round(plan.kp * 0.75, 6)), min(16, round(plan.kp * 1.5, 6))}
        derivatives = {plan.kd, max(0.005, round(plan.kd * 0.7, 6)), min(0.3, round(plan.kd * 1.5, 6))}
        accepted = []
        failures = 0
        for kp in sorted(gains):
            for kd in sorted(derivatives):
                candidate = plan.model_copy(update={"kp": kp, "kd": kd})
                try:
                    summary, _ = simulate(candidate)
                except HTTPException as exc:
                    if exc.status_code != 422:
                        raise
                    failures += 1
                    continue
                m = summary["metrics"]
                if (m["overshoot_pct"] <= max_overshoot and m["peak_iq"] <= max_iq
                        and m["tail_error_deg"] <= plan.target_deg * 0.02):
                    accepted.append(summary)
        accepted.sort(key=lambda s: (s["metrics"]["mae_deg"], s["metrics"]["peak_iq"]))
        return {"count": len(gains) * len(derivatives), "failed": failures, "accepted": accepted}

    @router.post("/runs", status_code=201)
    def save(plan: MotorPlan):
        summary, raw = simulate(plan)
        with closing(store.connect()) as db, db:
            db.execute("INSERT INTO motor_runs VALUES (?,?,?,?)", (
                summary["id"], summary["created_utc"], json.dumps(summary), zlib.compress(raw, 1)))
        return plot(summary, raw)

    @router.get("/runs")
    def recent():
        with closing(store.connect()) as db:
            return [json.loads(row[0]) for row in db.execute(
                "SELECT summary FROM motor_runs ORDER BY created_utc DESC LIMIT 50")]

    @router.get("/runs/{run_id}")
    def detail(run_id: str):
        return plot(*read(run_id))

    @router.get("/runs/{run_id}/samples.csv")
    def export(run_id: str):
        summary, raw = read(run_id)
        p = summary["parameters"]
        output = StringIO()
        writer = csv.writer(output)
        writer.writerow(["source", "run_id", "time_ms", "target_deg", *COLUMNS, "external_nm"])
        for i, values in enumerate(FRAME.iter_unpack(raw)):
            load = -p["load_nm"] if LOAD_START <= i < LOAD_END else 0
            writer.writerow([summary["source"], summary["id"], round(i / 30, 6), p["target_deg"],
                             *values, load])
        return Response(output.getvalue(), media_type="text/csv", headers={
            "Content-Disposition": f'attachment; filename="motor-{summary["id"]}.csv"'})

    return router
