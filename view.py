from html import escape
from pathlib import Path
from model import state

STYLE = (Path(__file__).parent / "style.css").read_text(encoding="utf-8")
NAMES = {"NORMAL": "Норма", "HIGH": "Выше нормы", "LOW": "Ниже нормы"}


def page(title, body, active):
    links = [("/", "Обзор"), ("/archive", "Архив"),
             ("/events", "События")]
    nav = "".join(
        f'<a class="{"active" if p == active else ""}" href="{p}">{name}</a>'
        for p, name in links
    )
    refresh = '<meta http-equiv="refresh" content="10">'
    return (f'<!doctype html><html lang="ru"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width">'
            f'{refresh}<title>{escape(title)}</title><style>{STYLE}</style>'
            f'</head><body><header><b>Мониторинг процессов</b>'
            f'<nav>{nav}</nav></header><main><small>УЧЕБНЫЙ СТЕНД / КОНТУР НАГРЕВА ВОДЫ</small>'
            f'<h1>{escape(title)}</h1>{body}</main></body></html>')


def form(action, text, token, hidden=""):
    return (f'<form method="post" action="{action}">'
            f'<input type="hidden" name="token" value="{token}">{hidden}'
            f'<button>{text}</button></form>')


def badge(level):
    return f'<span class="badge {level}">{NAMES[level]}</span>'


def number(value, unit):
    return (f"{value:.2f}" if unit == "МПа" else f"{value:g}").replace(".", ",")


def overview(db, token, limit):
    items = db.execute("SELECT * FROM sensor ORDER BY rowid").fetchall()
    count = db.execute("SELECT COUNT(DISTINCT stamp) FROM reading").fetchone()[0]
    cards = []
    for s in items:
        last = db.execute("SELECT stamp,value FROM reading WHERE sensor_code=? "
                          "ORDER BY stamp DESC LIMIT 1", (s["code"],)).fetchone()
        value, label, clock = "—", "Нет данных", "Ожидается отсчёт"
        if last:
            value = number(last["value"], s["unit"])
            label = badge(state(last["value"], s["low"], s["high"]))
            clock = last["stamp"][11:] + " UTC"
        lo, hi = (number(s[k], s["unit"]) for k in ("low", "high"))
        cards.append(f'<article><small>{s["code"]}</small><h2>{s["name"]}</h2>'
                     f'<strong>{value} <i>{s["unit"]}</i></strong><p>{label}</p>'
                     f'<footer>Диапазон {lo}–{hi}<br>{clock}</footer></article>')
    more = form("/step", "Следующий отсчёт", token) if count < limit else "Сценарий завершён"
    content = (f'<section class="cards">{"".join(cards)}</section><aside>'
               f'<div><b>Контрольная серия</b><br>Получено кадров: {count} из {limit}</div>'
               f'{more}</aside>')
    return page("Состояние контура", content, "/")


def series(db, code):
    s = db.execute("SELECT * FROM sensor WHERE code=?", (code,)).fetchone()
    if s is None:
        raise ValueError("Неизвестный датчик")
    rows = db.execute("SELECT stamp,value FROM reading WHERE sensor_code=? "
                      "ORDER BY stamp", (code,)).fetchall()
    return s, rows


def chart(rows, s):
    if not rows:
        return "<p>Для графика нужен хотя бы один отсчёт.</p>"
    low = min(s["low"], min(r["value"] for r in rows))
    high = max(s["high"], max(r["value"] for r in rows))
    def y(v):
        return 110 - 88 * (v-low)/(high-low)
    coords = [(70 + 570*i/max(1, len(rows)-1), y(r["value"]))
              for i, r in enumerate(rows)]
    points = " ".join(f"{x:.1f},{v:.1f}" for x, v in coords)
    parts = ['<svg viewBox="0 0 720 145" role="img" aria-label="График показаний">']
    for bound in (s["low"], s["high"]):
        pos = y(bound)
        parts.append(f'<path d="M65 {pos}H650" stroke="#ad8460" stroke-dasharray="5 4"/>'
                     f'<text x="12" y="{pos+5}">{number(bound,s["unit"])}</text>')
    parts.append(f'<polyline points="{points}" fill="none" stroke="#186269" stroke-width="3"/>')
    for x, v in coords:
        parts.append(f'<circle cx="{x}" cy="{v}" r="3.5" fill="#186269"/>')
    parts.append(f'<text x="65" y="138">{rows[0]["stamp"][11:]}</text>')
    if len(rows) > 1:
        parts.append(f'<text x="660" y="138" text-anchor="end">{rows[-1]["stamp"][11:]}</text>')
    return "".join(parts) + "</svg>"


def archive(db, code):
    s, rows = series(db, code)
    options = "".join(f'<option {"selected" if x[0]==code else ""}>{x[0]}</option>'
                      for x in db.execute("SELECT code FROM sensor ORDER BY rowid"))
    content = (f'<div class="tools"><form method="get"><label>Датчик '
               f'<select name="sensor">{options}</select></label> <button>Показать</button>'
               f'</form><a href="/export?sensor={code}">Скачать CSV</a></div>'
               f'<section><h2>{s["name"]}, {s["unit"]}</h2>{chart(rows,s)}</section>'
               '<table><tr><th>Время (UTC)</th><th>Значение</th><th>Состояние</th></tr>')
    for r in reversed(rows):
        label = badge(state(r["value"], s["low"], s["high"]))
        content += (f'<tr><td>{r["stamp"]}</td><td>{number(r["value"],s["unit"])} '
                    f'{s["unit"]}</td><td>{label}</td></tr>')
    return page("Архив показаний", content + "</table>", "/archive")


def events(db, token):
    rows = db.execute("SELECT * FROM event ORDER BY started DESC,id DESC").fetchall()
    content = '<p>Начало и окончание указаны по времени учебного процесса (UTC).</p>'
    content += ('<table><tr><th>Датчик</th><th>Отклонение</th><th>Начало</th>'
                '<th>Окончание</th><th>Подтверждение</th></tr>')
    for r in rows:
        hidden = f'<input type="hidden" name="id" value="{r["id"]}">'
        ack = "Подтверждено" if r["acknowledged"] else form("/ack", "Подтвердить", token, hidden)
        end = r["ended"][11:] if r["ended"] else "Открыто"
        content += (f'<tr><td>{r["sensor_code"]}</td><td>{badge(r["kind"])}</td>'
                    f'<td>{r["started"][11:]}</td><td>{end}</td><td>{ack}</td></tr>')
    if not rows:
        content += '<tr><td colspan="5">Отклонений пока нет.</td></tr>'
    return page("Журнал событий", content + "</table>", "/events")
