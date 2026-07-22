import json
import os
import webbrowser
import threading
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "clientes_data.json")


def load():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if "vendedores" not in data:
                data["vendedores"] = []
            if data["vendedores"] and not any(
                c.get("vendedor_id") for c in data.get("clientes", [])
            ):
                vid = data["vendedores"][0]["_id"]
                for c in data["clientes"]:
                    if not c.get("vendedor_id"):
                        c["vendedor_id"] = vid
            return data
        except Exception:
            pass
    return {
        "vendedores": [],
        "clientes": [],
        "servicios": {
            "Corte de cabello": {"color": "#3b82f6", "emoji": "\u2702\ufe0f"},
            "Barba": {"color": "#10b981", "emoji": "\U0001fa92"},
            "Cejas": {"color": "#f59e0b", "emoji": "\U0001f441\ufe0f"},
            "Completo": {"color": "#8b5cf6", "emoji": "\u2728"},
        },
    }


def save(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def next_id(collection):
    return max((item.get("_id", 0) for item in collection), default=0) + 1


@app.route("/")
def index():
    return render_template("index.html")


# ── VENDEDORES ────────────────────────────────────────────────────────────────


@app.route("/api/vendedores", methods=["GET"])
def listar_vendedores():
    data = load()
    return jsonify(data["vendedores"])


@app.route("/api/vendedores", methods=["POST"])
def crear_vendedor():
    data = load()
    body = request.get_json(force=True)
    nombre = body.get("nombre", "").strip()
    if not nombre:
        return jsonify({"error": "Nombre requerido"}), 400
    for v in data["vendedores"]:
        if v["nombre"].lower() == nombre.lower():
            return jsonify({"error": "Ya existe"}), 400
    vendedor = {
        "_id": next_id(data["vendedores"]),
        "nombre": nombre,
        "color": body.get("color", "#3b82f6"),
    }
    data["vendedores"].append(vendedor)
    save(data)
    return jsonify(vendedor), 201


@app.route("/api/vendedores/<int:vid>", methods=["PUT"])
def editar_vendedor(vid):
    data = load()
    body = request.get_json(force=True)
    for v in data["vendedores"]:
        if v["_id"] == vid:
            if "nombre" in body:
                v["nombre"] = body["nombre"].strip()
            if "color" in body:
                v["color"] = body["color"]
            save(data)
            return jsonify(v)
    return jsonify({"error": "No encontrado"}), 404


@app.route("/api/vendedores/<int:vid>", methods=["DELETE"])
def eliminar_vendedor(vid):
    data = load()
    data["vendedores"] = [v for v in data["vendedores"] if v["_id"] != vid]
    data["clientes"] = [c for c in data["clientes"] if c.get("vendedor_id") != vid]
    save(data)
    return jsonify({"ok": True})


# ── CLIENTES ──────────────────────────────────────────────────────────────────


@app.route("/api/clientes", methods=["GET"])
def listar_clientes():
    data = load()
    vid = request.args.get("vendedor_id", type=int)
    clientes = data["clientes"]
    if vid is not None:
        clientes = [c for c in clientes if c.get("vendedor_id") == vid]
    return jsonify(clientes)


@app.route("/api/clientes", methods=["POST"])
def crear_cliente():
    data = load()
    body = request.get_json(force=True)
    vendedor_id = body.get("vendedor_id")
    if not vendedor_id:
        return jsonify({"error": "vendedor_id requerido"}), 400
    if not any(v["_id"] == vendedor_id for v in data["vendedores"]):
        return jsonify({"error": "Vendedor no encontrado"}), 400
    cliente = {
        "_id": next_id(data["clientes"]),
        "vendedor_id": vendedor_id,
        "nombre": body.get("nombre", "").strip(),
        "telefono": body.get("telefono", "").strip(),
        "servicio": body.get("servicio", ""),
        "fecha_agenda": body.get("fecha_agenda", ""),
        "fecha_servicio": body.get("fecha_servicio", ""),
        "asistencia": False,
        "notas": body.get("notas", ""),
    }
    if not cliente["nombre"] or not cliente["telefono"]:
        return jsonify({"error": "Nombre y telefono son obligatorios"}), 400
    data["clientes"].append(cliente)
    save(data)
    return jsonify(cliente), 201


@app.route("/api/clientes/<int:cid>", methods=["PUT"])
def editar_cliente(cid):
    data = load()
    body = request.get_json(force=True)
    for c in data["clientes"]:
        if c["_id"] == cid:
            for k in ("nombre", "telefono", "servicio", "fecha_agenda",
                       "fecha_servicio", "asistencia", "notas"):
                if k in body:
                    c[k] = body[k]
            save(data)
            return jsonify(c)
    return jsonify({"error": "No encontrado"}), 404


@app.route("/api/clientes/<int:cid>", methods=["DELETE"])
def eliminar_cliente(cid):
    data = load()
    data["clientes"] = [c for c in data["clientes"] if c["_id"] != cid]
    save(data)
    return jsonify({"ok": True})


@app.route("/api/clientes/<int:cid>/asistencia", methods=["PATCH"])
def toggle_asistencia(cid):
    data = load()
    for c in data["clientes"]:
        if c["_id"] == cid:
            c["asistencia"] = not c.get("asistencia", False)
            save(data)
            return jsonify(c)
    return jsonify({"error": "No encontrado"}), 404


# ── SERVICIOS ─────────────────────────────────────────────────────────────────


@app.route("/api/servicios", methods=["GET"])
def listar_servicios():
    data = load()
    return jsonify(data.get("servicios", {}))


@app.route("/api/servicios", methods=["POST"])
def crear_servicio():
    data = load()
    body = request.get_json(force=True)
    nombre = body.get("nombre", "").strip()
    color = body.get("color", "#3b82f6")
    emoji = body.get("emoji", "\U0001f4cc")
    if not nombre:
        return jsonify({"error": "Nombre requerido"}), 400
    if "servicios" not in data:
        data["servicios"] = {}
    data["servicios"][nombre] = {"color": color, "emoji": emoji}
    save(data)
    return jsonify({"ok": True, "nombre": nombre, "color": color, "emoji": emoji})


@app.route("/api/servicios/<nombre>", methods=["PUT"])
def editar_servicio(nombre):
    data = load()
    body = request.get_json(force=True)
    if nombre in data.get("servicios", {}):
        if "color" in body:
            data["servicios"][nombre]["color"] = body["color"]
        if "emoji" in body:
            data["servicios"][nombre]["emoji"] = body["emoji"]
        save(data)
        return jsonify(data["servicios"][nombre])
    return jsonify({"error": "No encontrado"}), 404


@app.route("/api/servicios/<nombre>", methods=["DELETE"])
def eliminar_servicio(nombre):
    data = load()
    if nombre in data.get("servicios", {}):
        del data["servicios"][nombre]
        save(data)
        return jsonify({"ok": True})
    return jsonify({"error": "No encontrado"}), 404


if __name__ == "__main__":
    port = 5000
    threading.Timer(1.2, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    print(f"\n  Servidor: http://127.0.0.1:{port}\n")
    app.run(port=port, debug=False)
