"""Start the local Windows demo. The browser opens after Uvicorn reports ready."""
import threading
import time
import webbrowser

import uvicorn
from app import app


def main():
    server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=8001))

    def open_when_ready():
        while not server.started and not server.should_exit:
            time.sleep(0.1)
        if server.started:
            webbrowser.open('http://127.0.0.1:8001')

    threading.Thread(target=open_when_ready, daemon=True).start()
    server.run()


if __name__ == '__main__':
    main()
