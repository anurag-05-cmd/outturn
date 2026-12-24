"""Refresh a dedicated test snapshot before Playwright starts."""

import os
import shutil
import sqlite3
from pathlib import Path

import uvicorn

if __name__ == "__main__":
    source = Path(".local").resolve()
    target_dir = source / "browser-tests"
    target_dir.mkdir(exist_ok=True)
    os.environ["OUTTURN_HOME"] = str(target_dir)
    os.environ["GEMINI_API_KEY"] = ""
    src = sqlite3.connect(source / "outturn.db")
    target = sqlite3.connect(target_dir / "outturn.db")
    src.backup(target)
    src.close()
    target.execute("DELETE FROM reviews")
    target.commit()
    target.close()
    shutil.copyfile(source / "olist.zip", target_dir / "olist.zip")
    from outturn.api import app

    uvicorn.run(app, host="127.0.0.1", port=8477, access_log=False)
