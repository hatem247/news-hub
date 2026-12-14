import os
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

DB_PATH = Path(os.getenv("NEWS_HUB_DB_PATH", Path(__file__).with_name("news_hub.db"))).expanduser()
CHART_DIR = Path(__file__).parent / "static" / "charts"
CHART_DIR.mkdir(parents=True, exist_ok=True)

def build_analytics():
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT category, views, published_at FROM articles", conn)
    conn.close()
    if df.empty:
        df = pd.DataFrame({"category":["world","technology","sports","business"],
                           "views":[120,240,90,160],
                           "published_at":["2026-12-07","2026-12-08","2026-12-09","2026-12-10"]})
    views = np.array(df["views"].fillna(0), dtype=float)
    stats = {
        "average": round(float(np.mean(views)), 1) if len(views) else 0,
        "maximum": int(np.max(views)) if len(views) else 0,
        "std": round(float(np.std(views)), 1) if len(views) else 0,
        "categories": df.groupby("category").size().sort_values(ascending=False).to_dict()
    }
    counts = df.groupby("category").size().sort_values(ascending=False)
    plt.figure(figsize=(8, 4))
    counts.plot(kind="bar")
    plt.title("Articles by Category")
    plt.xlabel("Category")
    plt.ylabel("Number of articles")
    plt.tight_layout()
    plt.savefig(CHART_DIR / "categories.png", dpi=140)
    plt.close()
    plt.figure(figsize=(8, 4))
    if "published_at" in df:
        daily = df.groupby(df["published_at"].astype(str).str[:10]).size()
        daily.plot(kind="line", marker="o")
    plt.title("Published Articles Over Time")
    plt.xlabel("Date")
    plt.ylabel("Articles")
    plt.tight_layout()
    plt.savefig(CHART_DIR / "timeline.png", dpi=140)
    plt.close()
    stats["category_chart"] = "charts/categories.png"
    stats["timeline_chart"] = "charts/timeline.png"
    return stats
