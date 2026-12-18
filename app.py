import csv
import io
import secrets
from contextlib import closing
from urllib.parse import parse_qs
from wsgiref.simple_server import make_server

import view
from model import acknowledge, connect, initialize
from simulator import FRAMES, advance

TOKEN = secrets.token_urlsafe(24)


def application(env, respond):
    path = env["PATH_INFO"]
    method = env["REQUEST_METHOD"]
    query = parse_qs(env.get("QUERY_STRING", ""))
    code = query.get("sensor", ["TT-101"])[0]
    status = "200 OK"
    mime = "text/html; charset=utf-8"
    headers = []
    try:
        with closing(connect()) as db:
            if method == "POST" and path in ("/step", "/ack"):
                size = int(env.get("CONTENT_LENGTH") or "0")
                if not 0 < size <= 4096:
                    raise ValueError("Неверный размер формы")
                fields = parse_qs(env["wsgi.input"].read(size).decode())
                if not secrets.compare_digest(fields.get("token", [""])[0], TOKEN):
                    raise ValueError("Обновите страницу и повторите действие")
                if path == "/step":
                    advance(db)
                    target = "/"
                else:
                    acknowledge(db, int(fields.get("id", ["0"])[0]))
                    target = "/events"
                status, body = "303 See Other", ""
                headers.append(("Location", target))
            elif method != "GET":
                status, body = "405 Method Not Allowed", "Метод не поддерживается"
            elif path == "/":
                body = view.overview(db, TOKEN, len(FRAMES))
            elif path == "/events":
                body = view.events(db, TOKEN)
            elif path == "/archive":
                body = view.archive(db, code)
            elif path == "/export":
                sensor, rows = view.series(db, code)
                buf = io.StringIO(newline="")
                writer = csv.writer(buf, delimiter=";")
                writer.writerow(("sensor", "time_utc", "value", "unit"))
                for r in rows:
                    writer.writerow((code, r["stamp"], r["value"], sensor["unit"]))
                body, mime = "\ufeff" + buf.getvalue(), "text/csv; charset=utf-8"
                headers.append(("Content-Disposition",
                                f'attachment; filename="{code}.csv"'))
            else:
                status, body = "404 Not Found", "Страница отсутствует"
    except (ValueError, UnicodeError) as error:
        status, body = "400 Bad Request", str(error)
        mime = "text/plain; charset=utf-8"
    data = body.encode("utf-8")
    headers += [("Content-Type", mime), ("Content-Length", str(len(data))),
                ("Cache-Control", "no-store")]
    respond(status, headers)
    return [data]


if __name__ == "__main__":
    with closing(connect()) as db:
        initialize(db)
    with make_server("127.0.0.1", 8080, application) as server:
        print("Откройте http://127.0.0.1:8080/ в браузере.")
        server.serve_forever()
