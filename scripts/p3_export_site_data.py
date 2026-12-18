"""Write site/data/*: Lab runs, what-if grid, home-page findings. Run: .venv/Scripts/python scripts/p3_export_site_data.py"""
import pathlib
import sys
import time

from acc_lab.site_data import export_all

t0 = time.time()
export_all(pathlib.Path(__file__).resolve().parents[1], allow_dirty='--allow-dirty' in sys.argv)
print(f"site data written in {time.time() - t0:.0f} s")
