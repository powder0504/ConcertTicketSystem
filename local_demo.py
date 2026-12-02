"""Initialize and open the complete application in localhost SQLite mode."""
import argparse
import os
import threading
import webbrowser

os.environ["DB_ENGINE"] = "sqlite"

from werkzeug.security import generate_password_hash
from werkzeug.serving import make_server

from app import app, load_demo_shows
from db import initialize, transaction


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=5030)
    args = parser.parse_args()
    initialize()
    load_demo_shows()
    with transaction() as cursor:
        cursor.execute(
            "INSERT INTO users(username,password_hash,role) VALUES(%s,%s,'ADMIN') "
            "ON CONFLICT(username) DO NOTHING",
            ("demo_admin", generate_password_hash("Concert5003!")),
        )
    server = make_server("127.0.0.1", args.port, app, threaded=True)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Open {url} | Demo admin: demo_admin / Concert5003! | Ctrl+C to stop", flush=True)
    threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
