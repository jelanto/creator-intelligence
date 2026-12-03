"""Video-level summary: class shares, net sentiment score, agreement (Cohen's kappa),
engagement ratios and frequent words."""
import re
from collections import Counter

from .sentiment import CLASSES, POS, NEG

STOPWORDS = set("""
a about above after again against all am an and any are as at be because been before being below between both but by
can could did do does doing down during each few for from further had has have having he her here hers herself him
himself his how i if in into is it its itself just me more most my myself no nor not now of off on once only or other
our ours ourselves out over own same she should so some such than that the their theirs them themselves then there
these they this those through to too under until up very was we were what when where which while who whom why will
with would you your yours yourself yourselves im ive dont doesnt didnt cant wont isnt arent wasnt thats its youre
theyre one also get got like really video videos us u ur would could much many even still make made see go going
know way thing things
""".split())

# Small list of offensive words removed from the word cloud (extend as needed).
BLOCKED = set("""
fuck fucking shit bitch bastard asshole dick damn crap idiot stupid moron dumb
""".split())

WORD_RE = re.compile(r"[a-zA-Z][a-zA-Z']{2,}")


def cohen_kappa(a: list, b: list):
    """Cohen's kappa for two equal-length label lists. Returns (p_o, kappa)."""
    n = len(a)
    if n == 0:
        return 0.0, 0.0
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum((ca[k] / n) * (cb[k] / n) for k in set(ca) | set(cb))
    kappa = 1.0 if pe >= 1 else (po - pe) / (1 - pe)
    return po, kappa


def kappa_strength(k: float) -> str:
    """Landis and Koch (1977) interpretation."""
    if k < 0:
        return "Poor"
    for limit, name in ((0.20, "Slight"), (0.40, "Fair"), (0.60, "Moderate"), (0.80, "Substantial")):
        if k <= limit:
            return name
    return "Almost perfect"


def top_words(texts, n: int = 40) -> list:
    counts = Counter()
    for t in texts:
        for w in WORD_RE.findall(t.lower()):
            w = w.strip("'")
            if w not in STOPWORDS and w not in BLOCKED and len(w) > 2:
                counts[w] += 1
    return counts.most_common(n)


def _shares(labels):
    n = len(labels) or 1
    c = Counter(labels)
    return {k: round(100 * c[k] / n, 2) for k in CLASSES}, {k: c[k] for k in CLASSES}


def overall_label(nss: float) -> str:
    if nss >= 20:
        return "Positive"
    if nss <= -20:
        return "Negative"
    return "Mixed"


def summarize(df, video: dict) -> dict:
    """Everything the results page and history need, as plain numbers."""
    n = len(df)
    vd_pct, vd_cnt = _shares(list(df["vader_label"]))
    tb_pct, tb_cnt = _shares(list(df["tb_label"]))
    po, kappa = cohen_kappa(list(df["tb_label"]), list(df["vader_label"]))
    nss = round(vd_pct[POS] - vd_pct[NEG], 2)
    views, likes, comments = video.get("views", 0), video.get("likes"), video.get("comments", 0)
    lvr = round(100 * likes / views, 3) if views and likes is not None else None
    cvr = round(100 * comments / views, 3) if views else None
    mean = (lambda col: round(float(df[col].mean()), 4) if n else 0.0)
    return {
        "n": n,
        "pos_pct": vd_pct["positive"], "neu_pct": vd_pct["neutral"], "neg_pct": vd_pct["negative"],
        "pos_n": vd_cnt["positive"], "neu_n": vd_cnt["neutral"], "neg_n": vd_cnt["negative"],
        "tb_pos_pct": tb_pct["positive"], "tb_neu_pct": tb_pct["neutral"], "tb_neg_pct": tb_pct["negative"],
        "nss": nss, "overall": overall_label(nss),
        "mean_compound": mean("compound"), "mean_polarity": mean("polarity"),
        "mean_subjectivity": mean("subjectivity"), "mean_hybrid": mean("hybrid"),
        "agreement_pct": round(100 * po, 2), "kappa": round(kappa, 4), "kappa_strength": kappa_strength(kappa),
        "lvr": lvr, "cvr": cvr,
        "top_words": top_words(df["text"]) if n else [],
    }
