"""Open the application in a browser and serve it on localhost."""
import argparse
import os
import threading
import webbrowser

from werkzeug.serving import make_server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=("sqlite", "mysql"), default="sqlite")
    parser.add_argument("--port", type=int, default=5030)
    args = parser.parse_args()
    os.environ["DB_ENGINE"] = args.engine

    from app import app

    if args.engine == "sqlite":
        prepare_sqlite()
    server = make_server("127.0.0.1", args.port, app, threaded=True)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Open {url} | Ctrl+C to stop", flush=True)
    threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
    try:
        server.serve_forever()
    finally:
        server.server_close()


def prepare_sqlite():
    from werkzeug.security import generate_password_hash

    from app import load_demo_shows
    from db import initialize, transaction

    initialize()
    load_demo_shows()
    with transaction() as cursor:
        cursor.execute(
            "INSERT INTO users(username,password_hash,role) VALUES(%s,%s,'ADMIN') "
            "ON CONFLICT(username) DO NOTHING",
            ("demo_admin", generate_password_hash("Concert5003!")),
        )
    print("Demo admin: demo_admin / Concert5003!", flush=True)


if __name__ == "__main__":
    main()
