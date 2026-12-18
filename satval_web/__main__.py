"""Run with python -m satval_web (local PC only)."""
import argparse
import uvicorn

parser = argparse.ArgumentParser(description="SatVAL local DFD editor")
parser.add_argument("--port", type=int, default=8765)
args = parser.parse_args()
uvicorn.run("satval_web.app:app", host="127.0.0.1", port=args.port)
