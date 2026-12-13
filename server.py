# Servidor que ejecuta código Racket de forma aislada
import subprocess, tempfile, os
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)  # en producción limita a la URL de tu Google Site: CORS(app, origins=[...])

@app.post("/racket")
def racket():
    code = (request.get_json(silent=True) or {}).get("code", "")
    if len(code) > 5000:
        return jsonify(error="Código demasiado largo")
    src = "#lang racket\n(require racket/trace)\n" + code
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "p.rkt")
        open(path, "w", encoding="utf-8").write(src)
        try:
            r = subprocess.run(["racket", path], capture_output=True, text=True, timeout=5, cwd=d)
            return jsonify(salida=(r.stdout + r.stderr)[:5000])
        except subprocess.TimeoutExpired:
            return jsonify(error="Tiempo agotado (5 s)")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
