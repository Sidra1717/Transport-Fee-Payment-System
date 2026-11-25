"""Start the app.

    python run.py            -> production-style server (waitress) on port 5000
    python run.py --debug    -> Flask dev server with auto reload
"""
import argparse
import os

from transport import create_app
from transport.seed import seed_demo_data

app = create_app()


def main():
    parser = argparse.ArgumentParser(description="Campus Transport Fee Payment System")
    parser.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", 5000)))
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--no-seed", action="store_true", help="don't load demo data on first run")
    args = parser.parse_args()

    if not args.no_seed and app.extensions["db"].is_empty():
        print("First run: loading demo data...")
        seed_demo_data(app)

    print(f"Running on http://{args.host}:{args.port}  (Ctrl+C to stop)")
    if args.debug:
        app.run(host=args.host, port=args.port, debug=True)
    else:
        from waitress import serve
        serve(app, host=args.host, port=args.port, threads=16)


if __name__ == "__main__":
    main()
