import csv
from io import StringIO
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from backend.experiments.position_step import StepPlan, run_step
from backend.experiments.motor import motor_router
from backend.experiments.current import current_router
from backend.optimization.damping import optimize
from backend.storage import RunStore

ROOT = Path(__file__).resolve().parents[1]


class StepRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    target_deg: float = Field(ge=1, le=90)
    natural_hz: float = Field(ge=1, le=30)
    damping: float = Field(ge=0.05, le=2)


def create_app(database: Path | None = None):
    app = FastAPI(title="Moteus AI Lab · Offline", version="0.4.0")
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    store = RunStore(database or ROOT / "data" / "lab.sqlite3")
    app.include_router(motor_router(store))
    app.include_router(current_router(store))

    @app.get("/api/health")
    def health():
        return {"mode": "demo", "hardware_enabled": False, "version": app.version}

    @app.post("/api/preview")
    def preview(request: StepRequest):
        return run_step(StepPlan(**request.model_dump()))

    @app.post("/api/optimize")
    def tune(request: StepRequest, max_overshoot: float = 5):
        if not 0 <= max_overshoot <= 50:
            raise HTTPException(422, "超调量上限应在 0 至 50% 内")
        return optimize(StepPlan(**request.model_dump()), max_overshoot)

    @app.post("/api/runs/position-step", status_code=201)
    def position_step(request: StepRequest):
        run = run_step(StepPlan(**request.model_dump()))
        store.save(run)
        return run

    @app.get("/api/runs")
    def recent():
        return store.recent()

    @app.get("/api/runs/{run_id}")
    def by_id(run_id: str):
        run = store.get(run_id)
        if run is None:
            raise HTTPException(404, "未找到实验记录")
        return run

    @app.get("/api/runs/{run_id}/samples.csv")
    def samples(run_id: str):
        run = by_id(run_id)
        output = StringIO()
        writer = csv.writer(output)
        writer.writerow(["source", "run_id", "time_ms", "target_deg", "position_deg"])
        for t, pos in zip(run["time_ms"], run["position_deg"]):
            writer.writerow([run["source"], run["id"], t, run["parameters"]["target_deg"], pos])
        return Response(output.getvalue(), media_type="text/csv", headers={
            "Content-Disposition": f'attachment; filename="demo-{run["id"]}.csv"'})

    dist = ROOT / "frontend" / "dist"
    if (dist / "index.html").is_file():
        app.mount("/", StaticFiles(directory=dist, html=True))
    return app
