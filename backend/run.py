import os
import sys
import threading
import time
import webbrowser
from pathlib import Path

# asegurar imports al ejecutar como script/exe
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

def main():
    port = int(os.environ.get("APP_PORT", "8010"))
    host = os.environ.get("APP_HOST", "127.0.0.1")
    url = f"http://{host}:{port}"

    def _open():
        time.sleep(1.2)
        try:
            webbrowser.open(url)
        except Exception:
            pass

    threading.Thread(target=_open, daemon=True).start()
    import uvicorn
    uvicorn.run("app.main:app", host=host, port=port, log_level=os.environ.get("LOG_LEVEL", "info").lower())

if __name__ == "__main__":
    main()
