"""Charts drawn with Matplotlib/Seaborn and WordCloud, returned as base64 PNG strings
so they can be placed straight into the HTML pages."""
import base64
import io
import random

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import seaborn as sns  # noqa: E402

POS, NEU, NEG = "#22a06b", "#9aa3b2", "#e5484d"
BLUE, ORANGE, TEXT, GRID = "#3b6cf6", "#f08a3c", "#111827", "#e5e7eb"

sns.set_theme(style="white", rc={"axes.edgecolor": "#cbd5e1", "font.family": "DejaVu Sans"})


def _png(fig) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=160, bbox_inches="tight", transparent=True)
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def distribution_donut(s: dict) -> str:
    vals = [s["pos_pct"], s["neu_pct"], s["neg_pct"]]
    fig, ax = plt.subplots(figsize=(3.6, 3.6))
    if sum(vals) == 0:
        vals = [1, 1, 1]
    ax.pie(vals, colors=[POS, NEU, NEG], startangle=90, counterclock=False,
           wedgeprops=dict(width=0.32, edgecolor="white", linewidth=2))
    ax.text(0, 0.08, f"{s['n']:,}", ha="center", va="center", fontsize=20, fontweight="bold", color=TEXT)
    ax.text(0, -0.18, "comments", ha="center", va="center", fontsize=10, color="#6b7280")
    ax.set_aspect("equal")
    return _png(fig)


def comparison_bars(s: dict) -> str:
    labels = ["Positive", "Neutral", "Negative"]
    tb = [s["tb_pos_pct"], s["tb_neu_pct"], s["tb_neg_pct"]]
    vd = [s["pos_pct"], s["neu_pct"], s["neg_pct"]]
    fig, ax = plt.subplots(figsize=(4.6, 3.3))
    x = range(3)
    b1 = ax.bar([i - 0.2 for i in x], tb, 0.38, color=BLUE, label="TextBlob")
    b2 = ax.bar([i + 0.2 for i in x], vd, 0.38, color=ORANGE, label="VADER")
    for bar in list(b1) + list(b2):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1, f"{bar.get_height():.0f}%",
                ha="center", fontsize=8, color=TEXT)
    ax.set_xticks(list(x), labels)
    ax.set_ylabel("Share of comments (%)")
    ax.set_ylim(0, max(tb + vd + [10]) * 1.18)
    ax.yaxis.grid(True, color=GRID)
    ax.set_axisbelow(True)
    sns.despine(ax=ax, left=True)
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    return _png(fig)


def word_cloud(words: list) -> str:
    """words: list of (word, count). Uses the WordCloud library when installed."""
    if not words:
        return ""
    freqs = {w: c for w, c in words}
    palette = [BLUE, POS, ORANGE, "#7c5cff", "#0e9f9a", TEXT]
    try:
        from wordcloud import WordCloud
        wc = WordCloud(width=700, height=420, background_color=None, mode="RGBA", max_words=40,
                       color_func=lambda *a, **k: random.Random(a[0]).choice(palette),
                       prefer_horizontal=0.9).generate_from_frequencies(freqs)
        fig, ax = plt.subplots(figsize=(4.6, 2.8))
        ax.imshow(wc, interpolation="bilinear")
        ax.axis("off")
        return _png(fig)
    except ImportError:
        # Simple fallback so the page still works without the WordCloud package:
        # words laid out in rows, sized by frequency.
        fig, ax = plt.subplots(figsize=(4.6, 2.8))
        ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
        renderer = fig.canvas.get_renderer()
        inv = ax.transAxes.inverted()
        top = max(freqs.values())
        x, y, row_h = 0.02, 0.9, 0.0
        for i, (w, c) in enumerate(words[:20]):
            t = ax.text(x, y, w, fontsize=10 + 14 * c / top, color=palette[i % len(palette)],
                        fontweight="bold", va="top", transform=ax.transAxes)
            box = inv.transform(t.get_window_extent(renderer))
            width, height = box[1][0] - box[0][0], box[1][1] - box[0][1]
            if x + width > 0.98 and x > 0.02:          # wrap to the next row
                x, y = 0.02, y - row_h - 0.04
                row_h = 0.0
                t.set_position((x, y))
            if y - height < 0:
                t.remove()
                break
            x += width + 0.04
            row_h = max(row_h, height)
        return _png(fig)


def trend_line(history: list) -> str:
    """Positive share across the user's most recent analyses (oldest to newest)."""
    if len(history) < 2:
        return ""
    vals = [float(h["pos_pct"]) for h in history]
    fig, ax = plt.subplots(figsize=(6.4, 2.8))
    x = list(range(1, len(vals) + 1))
    ax.fill_between(x, vals, 0, color=BLUE, alpha=0.12)
    ax.plot(x, vals, color=BLUE, linewidth=2, marker="o", markersize=4)
    ax.set_xticks(x)
    ax.set_xlabel("Analysis (oldest → newest)")
    ax.set_ylabel("Positive comments (%)")
    ax.set_ylim(0, 100)
    ax.yaxis.grid(True, color=GRID)
    sns.despine(ax=ax, left=True)
    return _png(fig)
