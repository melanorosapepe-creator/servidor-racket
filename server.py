# Servidor que ejecuta código Racket. Solo responde a quien tenga sesión válida en el portal.
import subprocess, tempfile, os, time, resource, urllib.request, urllib.parse, json
from collections import defaultdict, deque
from flask import Flask, request, jsonify
from flask_cors import CORS

APPS_SCRIPT_URL = os.environ.get("APPS_SCRIPT_URL", "")   # la URL /exec de tu Apps Script
app = Flask(__name__)
CORS(app, origins=[r"https://.*\.googleusercontent\.com", r"https://script\.google\.com"])

validos = {}                       # token -> hasta cuándo se considera válido (caché de 60 s)
usos = defaultdict(deque)          # token -> momentos de uso (límite por minuto)

def sesion_valida(token):
    if not token or not APPS_SCRIPT_URL:
        return False
    if validos.get(token, 0) > time.time():
        return True
    try:
        url = APPS_SCRIPT_URL + "?action=validar&t=" + urllib.parse.quote(token)
        with urllib.request.urlopen(url, timeout=10) as r:
            ok = json.loads(r.read().decode()).get("ok") is True
    except Exception:
        return False
    if ok:
        validos[token] = time.time() + 60
    return ok

def limites():                     # se aplican solo al proceso de Racket
    resource.setrlimit(resource.RLIMIT_CPU, (6, 6))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1_000_000, 1_000_000))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))

@app.get("/")
def salud():
    return "ok"

@app.post("/racket")
def racket():
    datos = request.get_json(silent=True) or {}
    token = datos.get("token", "")
    if not sesion_valida(token):
        return jsonify(error="Sesión no válida. Entra de nuevo desde el portal."), 401
    q = usos[token]
    ahora = time.time()
    while q and q[0] < ahora - 60:
        q.popleft()
    if len(q) >= 10:
        return jsonify(error="Demasiadas ejecuciones. Espera un minuto."), 429
    q.append(ahora)
    code = datos.get("code", "")
    if len(code) > 5000:
        return jsonify(error="Código demasiado largo")
    src = "#lang racket\n(require racket/trace)\n" + code
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "p.rkt")
        open(path, "w", encoding="utf-8").write(src)
        try:
            r = subprocess.run(["racket", path], capture_output=True, text=True, timeout=5,
                               cwd=d, env={"PATH": os.environ.get("PATH", ""), "HOME": d},
                               preexec_fn=limites)
            return jsonify(salida=(r.stdout + r.stderr)[:5000])
        except subprocess.TimeoutExpired:
            return jsonify(error="Tiempo agotado (5 s)")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
