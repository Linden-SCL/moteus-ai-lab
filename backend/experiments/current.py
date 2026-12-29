"""Current mode pulse response and bounded bandwidth sweep, local host only."""
from contextlib import closing
import csv
from datetime import datetime, timezone
from io import StringIO
import json
import struct
from typing import Literal
from uuid import uuid4
import zlib

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.experiments.motor import run_native
from backend.storage import RunStore

FRAME = struct.Struct("<9f")
COLUMNS = ("id_a", "iq_a", "vd_v", "vq_v", "rpm", "torque_nm", "ia_a", "ib_a", "ic_a")
START, STOP, COUNT = 60, 420, 601
TICKS_PER_MS = 30


class CurrentPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    axis: Literal["q", "d"]
    target_a: float = Field(ge=-10, le=10)
    bandwidth_hz: int = Field(ge=100, le=1500)
    rotor: Literal["locked", "free"]

    @field_validator("target_a")
    @classmethod
    def check_amplitude(cls, value):
        if abs(value) < 0.5:
            raise ValueError("电流幅值不能小于 0.5 A")
        return value


def metrics(samples, target):
    # Normalize polarity first so a negative step has the same thresholds.
    response = [x / target for x in samples[START:STOP]]

    def crossing(level):
        for i, value in enumerate(response):
            if value >= level:
                if not i:
                    return 0.0
                prior = response[i - 1]
                return (i - 1 + (level - prior) / (value - prior)) / TICKS_PER_MS
        return None

    low, high = crossing(0.1), crossing(0.9)
    first_stable = 1 + max((i for i, v in enumerate(response) if abs(1 - v) > 0.02), default=-1)
    settled = first_stable <= len(response) - TICKS_PER_MS
    return {
        "rise_ms": high - low if high is not None else None,
        "overshoot_pct": max(0.0, max(response) - 1) * 100,
        "settling_ms": first_stable / TICKS_PER_MS if settled else None,
        "tail_error_a": max(abs(target - v) for v in samples[STOP-TICKS_PER_MS:STOP]),
    }


def simulate(plan):
    digest, raw = run_native(["current", plan.axis, plan.target_a, plan.bandwidth_hz, plan.rotor],
                             COUNT * FRAME.size, "控制器退出电流模式，请调整带宽或电流幅值")
    channel = int(plan.axis == "q")
    summary = {
        "id": uuid4().hex, "created_utc": datetime.now(timezone.utc).isoformat(),
        "source": "firmware_sim", "experiment": "current_step", "runner_sha256": digest,
        "parameters": plan.model_dump(),
        "metrics": metrics([v[channel] for v in FRAME.iter_unpack(raw)], plan.target_a),
    }
    return summary, raw


def waveform(summary, raw):
    p = summary["parameters"]
    return {**summary, "time_ms": [i / TICKS_PER_MS for i in range(COUNT)],
            "ref_a": [p["target_a"] if START <= i < STOP else 0 for i in range(COUNT)],
            **dict(zip(COLUMNS, zip(*FRAME.iter_unpack(raw))))}


def current_router(store: RunStore):
    router = APIRouter(prefix="/api/current")
    with closing(store.connect()) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS current_runs (
            id TEXT PRIMARY KEY, created_utc TEXT, summary TEXT, samples BLOB)""")

    @router.post("/preview")
    def preview(plan: CurrentPlan):
        return waveform(*simulate(plan))

    @router.post("/sweep")
    def sweep(plan: CurrentPlan):
        rows = []
        for hz in sorted({100, 200, 400, 800, 1200, 1500, plan.bandwidth_hz}):
            try:
                result, _ = simulate(plan.model_copy(update={"bandwidth_hz": hz}))
                rows.append({"bandwidth_hz": hz, "metrics": result["metrics"]})
            except HTTPException as exc:
                if exc.status_code != 422:
                    raise
                rows.append({"bandwidth_hz": hz, "metrics": None})
        return rows

    @router.post("/runs", status_code=201)
    def save(plan: CurrentPlan):
        summary, raw = simulate(plan)
        with closing(store.connect()) as db, db:
            db.execute("INSERT INTO current_runs VALUES (?,?,?,?)", (
                summary["id"], summary["created_utc"], json.dumps(summary), zlib.compress(raw)))
        return waveform(summary, raw)

    @router.get("/runs")
    def recent():
        with closing(store.connect()) as db:
            return [json.loads(row[0]) for row in db.execute(
                "SELECT summary FROM current_runs ORDER BY created_utc DESC LIMIT 50")]

    @router.get("/runs/{run_id}")
    def detail(run_id: str):
        with closing(store.connect()) as db:
            row = db.execute("SELECT summary,samples FROM current_runs WHERE id=?", (run_id,)).fetchone()
        if not row:
            raise HTTPException(404, "没有找到电流环记录")
        return waveform(json.loads(row[0]), zlib.decompress(row[1]))

    @router.get("/runs/{run_id}/samples.csv")
    def export(run_id: str):
        data = detail(run_id)
        p = data["parameters"]
        out = StringIO()
        writer = csv.writer(out)
        fields = ("time_ms", "ref_a", *COLUMNS)
        writer.writerow(["source", "run_id", "rotor", "axis", "bandwidth_hz", *fields])
        for values in zip(*(data[k] for k in fields)):
            writer.writerow([data["source"], data["id"], p["rotor"], p["axis"], p["bandwidth_hz"], *values])
        return Response(out.getvalue(), media_type="text/csv", headers={
            "Content-Disposition": f'attachment; filename="current-{data["id"]}.csv"'})

    return router
