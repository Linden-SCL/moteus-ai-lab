"""Run with the project Python. The HTTP server uses an isolated temporary database."""
from pathlib import Path
import json
import sys
import tempfile
import threading
import time
import socket
from urllib.request import Request, urlopen
from urllib.error import HTTPError

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
import run  # Configure optional local runtime dependencies.
import uvicorn
from backend.main import create_app


def check(base):
    def send(plan, path="/api/runs/position-step"):
        request = Request(base + path, data=json.dumps(plan).encode(),
                          headers={"Content-Type": "application/json"})
        return json.load(urlopen(request, timeout=30))

    assert b'id="app"' in urlopen(base, timeout=5).read()
    assert json.load(urlopen(base + "/api/health"))["hardware_enabled"] is False
    plan = {"damping": 0.5, "target_deg": 10, "natural_hz": 5}
    preview = send(plan, "/api/preview")
    assert preview["metrics"]["overshoot_pct"] > 15
    search = send(plan, "/api/optimize?max_overshoot=5")
    assert search["count"] == 196
    assert search["best"]["metrics"]["overshoot_pct"] <= 5
    assert search["best"]["metrics"]["settling_ms"] is not None
    assert search["best"]["parameters"]["natural_hz"] == 5
    assert json.load(urlopen(base + "/api/runs")) == []
    result = send(plan)
    assert result["source"] == "demo"
    for invalid in (dict(plan, damping=0), dict(plan, source="hardware")):
        try:
            send(invalid)
        except HTTPError as exc:
            assert exc.code == 422
        else:
            raise AssertionError("Invalid request accepted")
    assert len(json.load(urlopen(base + "/api/runs"))) == 1
    path = base + "/api/runs/" + result["id"]
    assert json.load(urlopen(path)) == result
    assert len(urlopen(path + "/samples.csv").read().splitlines()) == 1002

    motor = {"target_deg": 15, "kp": 4, "kd": 0.05, "inertia": 1, "load_nm": 0.06}
    path = base + "/api/motor/runs"
    preview = send(motor, "/api/motor/preview")
    assert preview["source"] == "firmware_sim"
    assert json.load(urlopen(path)) == []
    assert 9 < preview["position_deg"][1500] < 10
    assert 2 < preview["iq_a"][1500] < 2.5
    assert 0.055 < preview["torque_nm"][1500] < 0.065
    assert abs(preview["position_deg"][-1] - 15) < 0.1
    assert preview["metrics"]["peak_iq"] >= max(map(abs, preview["iq_a"]))
    search = send(motor, "/api/motor/search?max_iq=3&max_overshoot=5")
    assert search["count"] == 9 and search["accepted"]
    candidates = [row["metrics"] for row in search["accepted"]]
    assert all(m["peak_iq"] <= 3 and m["overshoot_pct"] <= 5 and m["tail_error_deg"] <= .3
               for m in candidates)
    assert candidates[0]["mae_deg"] < preview["metrics"]["mae_deg"]
    assert candidates == sorted(candidates, key=lambda m: m["mae_deg"])
    assert json.load(urlopen(path)) == []
    for invalid in (dict(motor, load_nm=-1), dict(motor, kp=20), dict(motor, device="can")):
        try:
            send(invalid, "/api/motor/runs")
        except HTTPError as exc:
            assert exc.code == 422
        else:
            raise AssertionError("Invalid motor parameters accepted")
    result = send(motor, "/api/motor/runs")
    assert result["metrics"] == preview["metrics"]
    assert len(json.load(urlopen(path))) == 1
    assert len(json.load(urlopen(base + "/api/runs"))) == 1
    detail = path + "/" + result["id"]
    assert json.load(urlopen(detail)) == result
    rows = urlopen(detail + "/samples.csv").read().splitlines()
    assert len(rows) == 30002
    assert [float(rows[t+1].split(b",")[-1]) for t in (11999, 12000, 17999, 18000)] == [0, -.06, -.06, 0]

    current = {"axis": "q", "target_a": 4, "bandwidth_hz": 400, "rotor": "locked"}
    path = base + "/api/current/runs"
    q = send(current, "/api/current/preview")
    assert len(q["iq_a"]) == 601 and q["time_ms"][-1] == 20
    assert q["ref_a"] == [0] * 60 + [4] * 360 + [0] * 181
    assert max(map(abs, q["rpm"])) == 0
    assert 4.4 < max(q["iq_a"]) < 4.5 and abs(q["iq_a"][400]-4) < .001
    assert max(map(abs, q["id_a"])) < .001 and max(q["vq_v"]) > 0
    assert max(abs(a+b+c) for a,b,c in zip(q["ia_a"],q["ib_a"],q["ic_a"])) < 1e-5
    assert 0 < q["metrics"]["rise_ms"] < q["metrics"]["settling_ms"] < 5
    free = send(dict(current, rotor="free"), "/api/current/preview")
    assert free["rpm"][420] > 200 and free["metrics"]["settling_ms"] is None
    negative = send(dict(current, axis="d", target_a=-4), "/api/current/preview")
    assert abs(negative["id_a"][400] + 4) < .001
    assert negative["metrics"]["overshoot_pct"] > 5 and negative["metrics"]["rise_ms"] > 0
    sweep = send(dict(current, bandwidth_hz=570), "/api/current/sweep")
    assert [r["bandwidth_hz"] for r in sweep] == [100, 200, 400, 570, 800, 1200, 1500]
    assert sweep[2]["metrics"] == q["metrics"]
    assert sweep[0]["metrics"]["rise_ms"] > sweep[-1]["metrics"]["rise_ms"]
    for change in ({"axis":"x"}, {"bandwidth_hz":1501}, {"target_a":0}, {"rotor":"real"}, {"flash":True}):
        try:
            send(dict(current, **change), "/api/current/runs")
        except HTTPError as exc:
            assert exc.code == 422
        else:
            raise AssertionError("Invalid current parameters accepted")
    assert json.load(urlopen(path)) == []
    saved = send(current, "/api/current/runs")
    assert len(json.load(urlopen(path))) == 1
    detail = path + "/" + saved["id"]
    assert json.load(urlopen(detail)) == saved
    samples = urlopen(detail + "/samples.csv").read().splitlines()
    assert len(samples) == 602 and b"bandwidth_hz" in samples[0]
    assert float(samples[61].split(b",")[6]) == 4
    print("Current tests OK", q["metrics"])


with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    app = create_app(Path(tmp) / "test.db")
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(0.05)
        assert server.started
        check("http://127.0.0.1:" + str(sock.getsockname()[1]))
        print("HTTP, validation, demo, history, replay and CSV OK")
    finally:
        server.should_exit = True
        thread.join(5)
