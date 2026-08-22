import json
import os
import webbrowser
import threading
from flask import Flask, render_template, request, jsonify

DATABASE_URL = os.environ.get("DATABASE_URL")

if DATABASE_URL:
    import psycopg2
    import psycopg2.extras

app = Flask(__name__)

DATABASE_URL = os.environ.get("DATABASE_URL")
LOCAL_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "clientes_data.json")


# ═══════════════════════════════════════════════════════════════════════════════
#  DATABASE HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

def get_db():
    conn = psycopg2.connect(DATABASE_URL, sslmode="require")
    conn.autocommit = True
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS vendedores (
            _id SERIAL PRIMARY KEY,
            nombre TEXT NOT NULL,
            color TEXT DEFAULT '#3b82f6'
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS servicios (
            nombre TEXT PRIMARY KEY,
            color TEXT DEFAULT '#3b82f6',
            emoji TEXT DEFAULT '📌'
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS clientes (
            _id SERIAL PRIMARY KEY,
            vendedor_id INTEGER REFERENCES vendedores(_id) ON DELETE CASCADE,
            nombre TEXT NOT NULL,
            telefono TEXT,
            servicio TEXT,
            fecha_agenda TEXT,
            fecha_servicio TEXT,
            asistencia BOOLEAN DEFAULT FALSE,
            pagado BOOLEAN DEFAULT FALSE,
            corte_num INTEGER DEFAULT 0,
            notas TEXT DEFAULT ''
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS cortes (
            _id SERIAL PRIMARY KEY,
            vendedor_id INTEGER REFERENCES vendedores(_id) ON DELETE CASCADE,
            corte_num INTEGER,
            fecha TEXT,
            cantidad INTEGER DEFAULT 0,
            clientes JSONB DEFAULT '[]'
        );
    """)
    # servicios por defecto
    cur.execute("SELECT COUNT(*) FROM servicios")
    if cur.fetchone()[0] == 0:
        defaults = [
            ("Corte de cabello", "#3b82f6", "✂️"),
            ("Barba", "#10b981", "🪒"),
            ("Cejas", "#f59e0b", "👁️"),
            ("Completo", "#8b5cf6", "✨"),
        ]
        for nombre, color, emoji in defaults:
            cur.execute("INSERT INTO servicios (nombre, color, emoji) VALUES (%s,%s,%s)",
                        (nombre, color, emoji))
    cur.close()
    conn.close()


def db_rows(cur, cols=None):
    if cols is None:
        cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def json_fallback():
    """Fallback a JSON para desarrollo local sin PostgreSQL."""
    if os.path.exists(LOCAL_JSON):
        try:
            with open(LOCAL_JSON, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "vendedores": [], "clientes": [], "cortes": [],
        "servicios": {
            "Corte de cabello": {"color": "#3b82f6", "emoji": "✂️"},
            "Barba": {"color": "#10b981", "emoji": "🪒"},
            "Cejas": {"color": "#f59e0b", "emoji": "👁️"},
            "Completo": {"color": "#8b5cf6", "emoji": "✨"},
        },
    }


def save_json(data):
    with open(LOCAL_JSON, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ═══════════════════════════════════════════════════════════════════════════════
#  PAGINA
# ═══════════════════════════════════════════════════════════════════════════════

@app.route("/")
def index():
    return render_template("index.html")


# ═══════════════════════════════════════════════════════════════════════════════
#  VENDEDORES
# ═══════════════════════════════════════════════════════════════════════════════

@app.route("/api/vendedores", methods=["GET"])
def listar_vendedores():
    if DATABASE_URL:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT _id, nombre, color FROM vendedores ORDER BY _id")
        result = db_rows(cur)
        cur.close(); conn.close()
        return jsonify(result)
    return jsonify(json_fallback()["vendedores"])


@app.route("/api/vendedores", methods=["POST"])
def crear_vendedor():
    body = request.get_json(force=True)
    nombre = body.get("nombre", "").strip()
    color = body.get("color", "#3b82f6")
    if not nombre:
        return jsonify({"error": "Nombre requerido"}), 400
    if DATABASE_URL:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT _id FROM vendedores WHERE LOWER(nombre)=LOWER(%s)", (nombre,))
        if cur.fetchone():
            cur.close(); conn.close()
            return jsonify({"error": "Ya existe"}), 400
        cur.execute("INSERT INTO vendedores (nombre, color) VALUES (%s,%s) RETURNING _id",
                    (nombre, color))
        vid = cur.fetchone()[0]
        cur.close(); conn.close()
        return jsonify({"_id": vid, "nombre": nombre, "color": color}), 201
    data = json_fallback()
    for v in data["vendedores"]:
        if v["nombre"].lower() == nombre.lower():
            return jsonify({"error": "Ya existe"}), 400
    vid = max((v["_id"] for v in data["vendedores"]), default=0) + 1
    data["vendedores"].append({"_id": vid, "nombre": nombre, "color": color})
    save_json(data)
    return jsonify({"_id": vid, "nombre": nombre, "color": color}), 201


@app.route("/api/vendedores/<int:vid>", methods=["PUT"])
def editar_vendedor(vid):
    body = request.get_json(force=True)
    if DATABASE_URL:
        conn = get_db()
        cur = conn.cursor()
        if "nombre" in body:
            cur.execute("UPDATE vendedores SET nombre=%s WHERE _id=%s",
                        (body["nombre"].strip(), vid))
        if "color" in body:
            cur.execute("UPDATE vendedores SET color=%s WHERE _id=%s",
                        (body["color"], vid))
        cur.execute("SELECT _id, nombre, color FROM vendedores WHERE _id=%s", (vid,))
        row = db_rows(cur)
        cur.close(); conn.close()
        return jsonify(row[0]) if row else (jsonify({"error": "No encontrado"}), 404)
    data = json_fallback()
    for v in data["vendedores"]:
        if v["_id"] == vid:
            if "nombre" in body: v["nombre"] = body["nombre"].strip()
            if "color" in body: v["color"] = body["color"]
            save_json(data); return jsonify(v)
    return jsonify({"error": "No encontrado"}), 404


@app.route("/api/vendedores/<int:vid>", methods=["DELETE"])
def eliminar_vendedor(vid):
    if DATABASE_URL:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM vendedores WHERE _id=%s", (vid,))
        cur.close(); conn.close()
        return jsonify({"ok": True})
    data = json_fallback()
    data["vendedores"] = [v for v in data["vendedores"] if v["_id"] != vid]
    data["clientes"] = [c for c in data["clientes"] if c.get("vendedor_id") != vid]
    data["cortes"] = [c for c in data.get("cortes", []) if c.get("vendedor_id") != vid]
    save_json(data)
    return jsonify({"ok": True})


# ═══════════════════════════════════════════════════════════════════════════════
#  CLIENTES
# ═══════════════════════════════════════════════════════════════════════════════

@app.route("/api/clientes", methods=["GET"])
def listar_clientes():
    vid = request.args.get("vendedor_id", type=int)
    if DATABASE_URL:
        conn = get_db()
        cur = conn.cursor()
        if vid is not None:
            cur.execute("SELECT * FROM clientes WHERE vendedor_id=%s ORDER BY _id", (vid,))
        else:
            cur.execute("SELECT * FROM clientes ORDER BY _id")
        result = db_rows(cur)
        cur.close(); conn.close()
        return jsonify(result)
    data = json_fallback()
    clientes = data["clientes"]
    if vid is not None:
        clientes = [c for c in clientes if c.get("vendedor_id") == vid]
    return jsonify(clientes)


@app.route("/api/clientes", methods=["POST"])
def crear_cliente():
    body = request.get_json(force=True)
    vendedor_id = body.get("vendedor_id")
    if not vendedor_id:
        return jsonify({"error": "vendedor_id requerido"}), 400
    nombre = body.get("nombre", "").strip()
    telefono = body.get("telefono", "").strip()
    if not nombre or not telefono:
        return jsonify({"error": "Nombre y telefono son obligatorios"}), 400
    if DATABASE_URL:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT _id FROM vendedores WHERE _id=%s", (vendedor_id,))
        if not cur.fetchone():
            cur.close(); conn.close()
            return jsonify({"error": "Vendedor no encontrado"}), 400
        cur.execute("""INSERT INTO clientes
            (vendedor_id, nombre, telefono, servicio, fecha_agenda, fecha_servicio, notas)
            VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING _id""",
            (vendedor_id, nombre, telefono,
             body.get("servicio", ""), body.get("fecha_agenda", ""),
             body.get("fecha_servicio", ""), body.get("notas", "")))
        cid = cur.fetchone()[0]
        cur.execute("SELECT * FROM clientes WHERE _id=%s", (cid,))
        result = db_rows(cur)
        cur.close(); conn.close()
        return jsonify(result[0]), 201
    data = json_fallback()
    cid = max((c["_id"] for c in data["clientes"]), default=0) + 1
    cliente = {
        "_id": cid, "vendedor_id": vendedor_id,
        "nombre": nombre, "telefono": telefono,
        "servicio": body.get("servicio", ""),
        "fecha_agenda": body.get("fecha_agenda", ""),
        "fecha_servicio": body.get("fecha_servicio", ""),
        "asistencia": False, "pagado": False, "corte_num": 0,
        "notas": body.get("notas", ""),
    }
    data["clientes"].append(cliente)
    save_json(data)
    return jsonify(cliente), 201


@app.route("/api/clientes/<int:cid>", methods=["PUT"])
def editar_cliente(cid):
    body = request.get_json(force=True)
    fields = ("nombre", "telefono", "servicio", "fecha_agenda",
              "fecha_servicio", "asistencia", "pagado", "corte_num", "notas")
    updates = {k: body[k] for k in fields if k in body}
    if not updates:
        return jsonify({"error": "Nada que actualizar"}), 400
    if DATABASE_URL:
        conn = get_db()
        cur = conn.cursor()
        set_clause = ", ".join(f"{k}=%s" for k in updates)
        vals = list(updates.values()) + [cid]
        cur.execute(f"UPDATE clientes SET {set_clause} WHERE _id=%s", vals)
        cur.execute("SELECT * FROM clientes WHERE _id=%s", (cid,))
        row = db_rows(cur)
        cur.close(); conn.close()
        return jsonify(row[0]) if row else (jsonify({"error": "No encontrado"}), 404)
    data = json_fallback()
    for c in data["clientes"]:
        if c["_id"] == cid:
            c.update(updates)
            save_json(data); return jsonify(c)
    return jsonify({"error": "No encontrado"}), 404


@app.route("/api/clientes/<int:cid>", methods=["DELETE"])
def eliminar_cliente(cid):
    if DATABASE_URL:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM clientes WHERE _id=%s", (cid,))
        cur.close(); conn.close()
        return jsonify({"ok": True})
    data = json_fallback()
    data["clientes"] = [c for c in data["clientes"] if c["_id"] != cid]
    save_json(data)
    return jsonify({"ok": True})


@app.route("/api/clientes/<int:cid>/asistencia", methods=["PATCH"])
def toggle_asistencia(cid):
    if DATABASE_URL:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("UPDATE clientes SET asistencia = NOT asistencia WHERE _id=%s RETURNING *", (cid,))
        row = db_rows(cur)
        cur.close(); conn.close()
        return jsonify(row[0]) if row else (jsonify({"error": "No encontrado"}), 404)
    data = json_fallback()
    for c in data["clientes"]:
        if c["_id"] == cid:
            c["asistencia"] = not c.get("asistencia", False)
            save_json(data); return jsonify(c)
    return jsonify({"error": "No encontrado"}), 404


# ═══════════════════════════════════════════════════════════════════════════════
#  CORTE DE PAGO
# ═══════════════════════════════════════════════════════════════════════════════

@app.route("/api/vendedores/<int:vid>/corte", methods=["POST"])
def hacer_corte(vid):
    from datetime import datetime as dt
    now = dt.now().strftime("%Y-%m-%d %H:%M")

    if DATABASE_URL:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT * FROM vendedores WHERE _id=%s", (vid,))
        vend = db_rows(cur)
        if not vend:
            cur.close(); conn.close()
            return jsonify({"error": "Vendedor no encontrado"}), 404

        cur.execute("""SELECT * FROM clientes
            WHERE vendedor_id=%s AND asistencia=TRUE AND pagado=FALSE""", (vid,))
        pendientes = db_rows(cur)
        if not pendientes:
            cur.close(); conn.close()
            return jsonify({"error": "No hay clientes asistidos pendientes de pago"}), 400

        cur.execute("SELECT COALESCE(MAX(corte_num),0) FROM clientes WHERE vendedor_id=%s", (vid,))
        siguiente = cur.fetchone()[0] + 1

        ids = [c["_id"] for c in pendientes]
        cur.execute(f"UPDATE clientes SET pagado=TRUE, corte_num=%s WHERE _id IN ({','.join(['%s']*len(ids))})",
                    [siguiente] + ids)

        clientes_json = [
            {"nombre": c["nombre"], "telefono": c["telefono"],
             "servicio": c["servicio"], "fecha_servicio": c.get("fecha_servicio", "")}
            for c in pendientes
        ]
        cur.execute("""INSERT INTO cortes (vendedor_id, corte_num, fecha, cantidad, clientes)
            VALUES (%s,%s,%s,%s,%s) RETURNING _id""",
            (vid, siguiente, now, len(pendientes), json.dumps(clientes_json)))
        corte_id = cur.fetchone()[0]
        cur.close(); conn.close()
        return jsonify({"ok": True, "corte_num": siguiente, "cantidad": len(pendientes)})

    data = json_fallback()
    clientes_v = [c for c in data["clientes"] if c.get("vendedor_id") == vid]
    pendientes = [c for c in clientes_v if c.get("asistencia") and not c.get("pagado")]
    if not pendientes:
        return jsonify({"error": "No hay clientes asistidos pendientes de pago"}), 400

    cortes_nums = [c.get("corte_num", 0) for c in clientes_v]
    siguiente = max(cortes_nums, default=0) + 1
    for c in pendientes:
        c["pagado"] = True
        c["corte_num"] = siguiente

    if "cortes" not in data:
        data["cortes"] = []
    data["cortes"].append({
        "_id": max((x["_id"] for x in data["cortes"]), default=0) + 1,
        "vendedor_id": vid, "corte_num": siguiente, "fecha": now,
        "cantidad": len(pendientes),
        "clientes": [{"nombre": c["nombre"], "telefono": c["telefono"],
                       "servicio": c["servicio"], "fecha_servicio": c.get("fecha_servicio", "")}
                      for c in pendientes],
    })
    save_json(data)
    return jsonify({"ok": True, "corte_num": siguiente, "cantidad": len(pendientes)})


@app.route("/api/cortes", methods=["GET"])
def listar_cortes():
    vid = request.args.get("vendedor_id", type=int)
    if DATABASE_URL:
        conn = get_db()
        cur = conn.cursor()
        if vid is not None:
            cur.execute("SELECT * FROM cortes WHERE vendedor_id=%s ORDER BY _id DESC", (vid,))
        else:
            cur.execute("SELECT * FROM cortes ORDER BY _id DESC")
        result = db_rows(cur)
        cur.close(); conn.close()
        return jsonify(result)
    data = json_fallback()
    cortes = data.get("cortes", [])
    if vid is not None:
        cortes = [c for c in cortes if c.get("vendedor_id") == vid]
    cortes.sort(key=lambda x: x.get("_id", 0), reverse=True)
    return jsonify(cortes)


# ═══════════════════════════════════════════════════════════════════════════════
#  SERVICIOS
# ═══════════════════════════════════════════════════════════════════════════════

@app.route("/api/servicios", methods=["GET"])
def listar_servicios():
    if DATABASE_URL:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT nombre, color, emoji FROM servicios ORDER BY nombre")
        rows = cur.fetchall()
        cur.close(); conn.close()
        return jsonify({r[0]: {"color": r[1], "emoji": r[2]} for r in rows})
    return jsonify(json_fallback()["servicios"])


@app.route("/api/servicios", methods=["POST"])
def crear_servicio():
    body = request.get_json(force=True)
    nombre = body.get("nombre", "").strip()
    color = body.get("color", "#3b82f6")
    emoji = body.get("emoji", "📌")
    if not nombre:
        return jsonify({"error": "Nombre requerido"}), 400
    if DATABASE_URL:
        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute("INSERT INTO servicios (nombre, color, emoji) VALUES (%s,%s,%s)",
                        (nombre, color, emoji))
        except psycopg2.errors.UniqueViolation:
            cur.close(); conn.close()
            return jsonify({"error": "Ya existe"}), 400
        cur.close(); conn.close()
        return jsonify({"ok": True, "nombre": nombre, "color": color, "emoji": emoji}), 201
    data = json_fallback()
    data["servicios"][nombre] = {"color": color, "emoji": emoji}
    save_json(data)
    return jsonify({"ok": True, "nombre": nombre, "color": color, "emoji": emoji}), 201


@app.route("/api/servicios/<nombre>", methods=["PUT"])
def editar_servicio(nombre):
    body = request.get_json(force=True)
    if DATABASE_URL:
        conn = get_db()
        cur = conn.cursor()
        if "color" in body:
            cur.execute("UPDATE servicios SET color=%s WHERE nombre=%s", (body["color"], nombre))
        if "emoji" in body:
            cur.execute("UPDATE servicios SET emoji=%s WHERE nombre=%s", (body["emoji"], nombre))
        cur.execute("SELECT nombre, color, emoji FROM servicios WHERE nombre=%s", (nombre,))
        row = cur.fetchone()
        cur.close(); conn.close()
        if row:
            return jsonify({"nombre": row[0], "color": row[1], "emoji": row[2]})
        return jsonify({"error": "No encontrado"}), 404
    data = json_fallback()
    if nombre in data.get("servicios", {}):
        if "color" in body: data["servicios"][nombre]["color"] = body["color"]
        if "emoji" in body: data["servicios"][nombre]["emoji"] = body["emoji"]
        save_json(data); return jsonify(data["servicios"][nombre])
    return jsonify({"error": "No encontrado"}), 404


@app.route("/api/servicios/<nombre>", methods=["DELETE"])
def eliminar_servicio(nombre):
    if DATABASE_URL:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("DELETE FROM servicios WHERE nombre=%s", (nombre,))
        cur.close(); conn.close()
        return jsonify({"ok": True})
    data = json_fallback()
    if nombre in data.get("servicios", {}):
        del data["servicios"][nombre]
        save_json(data); return jsonify({"ok": True})
    return jsonify({"error": "No encontrado"}), 404


# ═══════════════════════════════════════════════════════════════════════════════
#  MAIN
# ═══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    if DATABASE_URL:
        print("  Conectado a PostgreSQL (produccion)")
        init_db()
    else:
        print("  Usando JSON local (desarrollo)")
    port = int(os.environ.get("PORT", 5000))
    if not DATABASE_URL:
        threading.Timer(1.2, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    print(f"\n  Servidor: http://127.0.0.1:{port}\n")
    app.run(port=port, debug=not DATABASE_URL)
