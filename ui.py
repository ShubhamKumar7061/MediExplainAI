
"""Visual styling and small HTML components. All dynamic text is HTML-escaped."""
from html import escape

from modules.lab_extractor import BELOW, WITHIN, ABOVE

CSS = """
<style>
.block-container {
    max-width: 1280px;
    padding-top: 2rem;
    padding-bottom: 3rem;
}

h1, h2, h3 {
    color: #102A56;
    letter-spacing: -0.5px;
    font-weight: 700;
}

/* Sidebar */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #102A56 0%, #174B82 100%);
}

[data-testid="stSidebar"] p,
[data-testid="stSidebar"] span,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3 {
    color: #FFFFFF;
}

/* Hero */
.hero {
    background: linear-gradient(120deg, #102A56, #1769AA);
    color: white;
    border-radius: 20px;
    padding: 34px;
    box-shadow: 0 12px 30px rgba(16,42,86,.14);
    margin-bottom: 25px;
}

.hero h1 {
    color: white;
    font-size: 2.15rem;
    margin: 0 0 8px;
}

.hero p {
    color: #DCEBFF;
    line-height: 1.7;
    margin: 0;
}

/* Cards */
.grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    gap: 18px;
    margin: 12px 0 24px;
}

.card {
    background: #FFFFFF;
    border: 1px solid #E4ECF5;
    border-radius: 17px;
    padding: 21px;
    box-shadow: 0 5px 18px rgba(16,42,67,.055);
    color: #102A43;
    transition: transform .2s ease, box-shadow .2s ease;
}

.card:hover {
    transform: translateY(-3px);
    box-shadow: 0 10px 24px rgba(16,42,67,.10);
}

.card .icon {
    font-size: 1.8rem;
    margin-bottom: 9px;
}

.card h4 {
    color: #102A56;
    font-size: 1.05rem;
    margin: 5px 0 7px;
}

.card p {
    color: #62758B;
    font-size: .9rem;
    line-height: 1.6;
    margin: 0;
}

/* Dashboard statistics */
.stat .num {
    font-size: 2.15rem;
    font-weight: 750;
    color: #1769AA;
    line-height: 1.25;
    margin-bottom: 7px;
}

/* Tables */
.table-wrap {
    overflow-x: auto;
    border: 1px solid #E2EAF4;
    border-radius: 15px;
    box-shadow: 0 4px 15px rgba(16,42,67,.045);
    margin-bottom: 20px;
}

table.med {
    width: 100%;
    border-collapse: collapse;
    font-size: .92rem;
    margin: 0;
}

table.med th {
    background: #EFF5FC;
    color: #102A56;
    text-align: left;
    padding: 14px;
}

table.med td {
    padding: 13px 14px;
    border-top: 1px solid #E9EFF6;
    color: #334E68;
}

/* Status badges */
.badge {
    display: inline-block;
    padding: 5px 11px;
    border-radius: 99px;
    font-size: .77rem;
    font-weight: 650;
    white-space: nowrap;
}

.b-low {
    background: #FFF4D8;
    color: #946200;
}

.b-high {
    background: #FCE8E6;
    color: #B3261E;
}

.b-ok {
    background: #E4F5EB;
    color: #167347;
}

.b-na {
    background: #EDF1F5;
    color: #526579;
}

/* Sidebar pills */
.pill {
    border-radius: 12px;
    padding: 11px 13px;
    background: rgba(255,255,255,.12);
    font-size: .86rem;
    margin: 7px 0;
    color: white;
}

/* Disclaimer */
.disclaimer {
    background: #EFF6FF;
    border-left: 4px solid #2878C8;
    border-radius: 10px;
    padding: 14px 17px;
    font-size: .86rem;
    color: #294766;
    margin-top: 25px;
    line-height: 1.6;
}

/* Buttons and inputs */
.stButton > button {
    border-radius: 10px;
    min-height: 42px;
    font-weight: 600;
    transition: all .2s ease;
}

.stTextInput input,
.stTextArea textarea {
    border-radius: 10px;
}

/* Responsive design */
@media (max-width: 768px) {
    .block-container {
        padding: 1rem 1rem 2rem;
    }

    .hero {
        padding: 23px;
        border-radius: 15px;
    }

    .hero h1 {
        font-size: 1.65rem;
    }

    .grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 10px;
    }

    .card {
        padding: 14px;
    }

    .stat .num {
        font-size: 1.7rem;
    }
}

@media (max-width: 420px) {
    .grid {
        grid-template-columns: 1fr;
    }
}
</style>
"""

BADGES = {
    BELOW: ("b-low", "▼ "),
    ABOVE: ("b-high", "▲ "),
    WITHIN: ("b-ok", "✓ ")
}


def badge(status):
    css, icon = BADGES.get(status, ("b-na", "— "))
    return f'<span class="badge {css}">{icon}{escape(status)}</span>'


def table(headers, rows, raw_columns=()):
    head = "".join(f"<th>{escape(h)}</th>" for h in headers)
    body = ""

    for row in rows:
        cells = "".join(
            f"<td>{c if i in raw_columns else escape(str(c))}</td>"
            for i, c in enumerate(row)
        )
        body += f"<tr>{cells}</tr>"

    return (
        f'<div class="table-wrap"><table class="med">'
        f'<thead><tr>{head}</tr></thead>'
        f'<tbody>{body}</tbody></table></div>'
    )


def cards(items):
    """items: (icon, title, text)"""
    inner = "".join(
        f'<div class="card"><div class="icon">{i}</div>'
        f'<h4>{escape(t)}</h4><p>{escape(p)}</p></div>'
        for i, t, p in items
    )
    return f'<div class="grid">{inner}</div>'


def stats(items):
    """items: (number, label)"""
    inner = "".join(
        f'<div class="card stat"><div class="num">{escape(str(n))}</div>'
        f'<p>{escape(label)}</p></div>'
        for n, label in items
    )
    return f'<div class="grid">{inner}</div>'
