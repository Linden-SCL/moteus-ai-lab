"""Launch the local browser UI without a console and retire idle desktop sessions."""
import asyncio
import ctypes
import os
from pathlib import Path
import socket
import sys
import time
import traceback
import webbrowser


def launch():
    import run  # Load the bundled Python modules on this workstation.
    import uvicorn
    from backend.main import create_app

    app = create_app()
    last_seen = time.monotonic()

    @app.middleware("http")
    async def track_activity(request, call_next):
        nonlocal last_seen
        last_seen = time.monotonic()
        return await call_next(request)

    with socket.socket() as listener:
        try:
            listener.bind(("127.0.0.1", 8000))
        except OSError:
            listener.bind(("127.0.0.1", 0))
        url = "http://127.0.0.1:" + str(listener.getsockname()[1]) + "/"
        if "--current" in sys.argv[1:]:
            url += "#current"
        config = uvicorn.Config(app, log_config=None, access_log=False)
        server = uvicorn.Server(config)

        async def serve():
            task = asyncio.create_task(server.serve(sockets=[listener]))
            try:
                while not server.started and not task.done():
                    await asyncio.sleep(0.05)
                if server.started:
                    if not webbrowser.open(url):
                        raise RuntimeError("无法打开默认浏览器。请检查 Windows 默认应用设置。")
                    while not task.done() and time.monotonic() - last_seen < 125:
                        await asyncio.sleep(3)
            finally:
                server.should_exit = True
                await task

        asyncio.run(serve())


if __name__ == "__main__":
    try:
        os.chdir(Path(__file__).resolve().parent)
        launch()
    except Exception as exc:
        Path("desktop.log").write_text(traceback.format_exc(), encoding="utf-8")
        ctypes.windll.user32.MessageBoxW(0, f"启动失败：{exc}\n请查看项目内的 desktop.log", "Moteus AI Lab", 16)
