"""Datos del agente. Los CSV inicializan la base una sola vez."""
import csv
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parent
ESQUEMAS = {
    "clientes": "id_cliente TEXT PRIMARY KEY, nombre TEXT, documento TEXT, telefono TEXT, ciudad TEXT",
    "scooters": "id_scooter TEXT PRIMARY KEY, modelo TEXT, placa TEXT, estado TEXT, bateria_pct INTEGER, tarifa_hora_soles INTEGER",
    "alquileres": "id_alquiler TEXT PRIMARY KEY, id_cliente TEXT REFERENCES clientes, id_scooter TEXT REFERENCES scooters, fecha_inicio TEXT, fecha_fin TEXT, horas INTEGER",
    "pagos": "id_pago TEXT PRIMARY KEY, id_alquiler TEXT UNIQUE REFERENCES alquileres, monto_soles INTEGER, metodo TEXT, fecha_pago TEXT, estado TEXT",
}


@contextmanager
def conexion():
    directorio = Path(os.getenv("DATA_DIR") or RAIZ / "var")
    directorio.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(directorio / "scooters.sqlite3", timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        with db:
            yield db
    finally:
        db.close()


def inicializar():
    with conexion() as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("PRAGMA user_version").fetchone()[0] == 1:
            return
        for tabla, esquema in ESQUEMAS.items():
            db.execute(f"CREATE TABLE {tabla} ({esquema})")
            columnas = [c["name"] for c in db.execute(f"PRAGMA table_info({tabla})")]
            with (RAIZ / "datos" / f"{tabla}.csv").open(encoding="utf-8-sig", newline="") as f:
                datos = csv.DictReader(f)
                if datos.fieldnames != columnas:
                    raise ValueError(f"Revisar las columnas de {tabla}.csv")
                parametros = ", ".join(f":{c}" for c in columnas)
                db.executemany(f"INSERT INTO {tabla} VALUES ({parametros})", datos)
        db.execute("PRAGMA user_version=1")


def ahora():
    return datetime.now(ZoneInfo("America/Lima")).replace(tzinfo=None, second=0, microsecond=0)


LIBRES = """SELECT s.* FROM scooters s WHERE s.estado='disponible' AND NOT EXISTS (
    SELECT 1 FROM alquileres a WHERE a.id_scooter=s.id_scooter
    AND a.fecha_inicio <= ? AND a.fecha_fin > ?)"""


def scooters_disponibles() -> dict:
    """Lista los scooters disponibles para alquilar ahora."""
    fecha = ahora().isoformat(" ", "minutes")
    with conexion() as db:
        filas = [dict(r) for r in db.execute(LIBRES, (fecha, fecha))]
    return {"cantidad": len(filas), "scooters": filas}


def buscar_cliente(nombre: str) -> dict:
    """Busca clientes por nombre o parte del nombre."""
    with conexion() as db:
        filas = db.execute("SELECT id_cliente, nombre, ciudad FROM clientes")
        return {"clientes": [dict(r) for r in filas if nombre.casefold() in r["nombre"].casefold()]}


def alquileres_de_cliente(id_cliente: str) -> dict:
    """Devuelve los alquileres de un cliente."""
    with conexion() as db:
        filas = db.execute("SELECT * FROM alquileres WHERE id_cliente=?", (id_cliente,))
        return {"alquileres": [dict(r) for r in filas]}


def detalle_alquiler(id_alquiler: str) -> dict:
    """Muestra el detalle, la tarifa total y los pagos de un alquiler."""
    with conexion() as db:
        fila = db.execute("SELECT * FROM alquileres WHERE id_alquiler=?", (id_alquiler,)).fetchone()
        if not fila:
            return {"error": "No existe ese alquiler"}
        tarifa = db.execute("SELECT tarifa_hora_soles FROM scooters WHERE id_scooter=?", (fila["id_scooter"],)).fetchone()[0]
        pagos = db.execute("SELECT * FROM pagos WHERE id_alquiler=?", (id_alquiler,))
        return {"alquiler": [dict(fila)], "monto_a_pagar_soles": fila["horas"] * tarifa,
                "pagos": [dict(r) for r in pagos]}


def resumen_ingresos() -> dict:
    """Calcula el total pagado y el pendiente de cobro, en soles."""
    with conexion() as db:
        totales = dict(db.execute("SELECT estado, SUM(monto_soles) FROM pagos GROUP BY estado"))
    return {"total_pagado": totales.get("pagado", 0), "total_pendiente": totales.get("pendiente", 0)}


def ingresos_por_metodo() -> dict:
    """Suma los ingresos cobrados agrupados por método de pago."""
    with conexion() as db:
        filas = db.execute("SELECT metodo, SUM(monto_soles) FROM pagos WHERE estado='pagado' GROUP BY metodo").fetchall()
    return {"etiquetas": [r[0] for r in filas], "valores": [r[1] for r in filas]}


def horas_por_scooter() -> dict:
    """Suma las horas alquiladas por cada scooter."""
    with conexion() as db:
        filas = db.execute("SELECT id_scooter, SUM(horas) FROM alquileres GROUP BY id_scooter").fetchall()
    return {"etiquetas": [r[0] for r in filas], "valores": [r[1] for r in filas]}


def registrar_alquiler(id_cliente: str, id_scooter: str, horas: int) -> dict:
    """Registra un alquiler desde ahora y genera su cobro pendiente."""
    if type(horas) is not int or horas < 1:
        return {"error": "Las horas deben ser un entero positivo."}
    inicio = ahora()
    try:
        fin = inicio + timedelta(hours=horas)
    except OverflowError:
        return {"error": "La duración excede el calendario."}
    desde, hasta = (f.isoformat(" ", "minutes") for f in (inicio, fin))
    with conexion() as db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM clientes WHERE id_cliente=?", (id_cliente,)).fetchone():
            return {"error": "Cliente desconocido."}
        scooter = db.execute("SELECT * FROM scooters WHERE id_scooter=?", (id_scooter,)).fetchone()
        cruce = db.execute("""SELECT 1 FROM alquileres WHERE id_scooter=?
            AND fecha_inicio < ? AND fecha_fin > ?""", (id_scooter, hasta, desde)).fetchone()
        if not scooter or scooter["estado"] != "disponible" or cruce:
            return {"error": "Scooter no disponible para ese horario."}
        numero = db.execute("SELECT COALESCE(MAX(CAST(substr(id_alquiler,2) AS INTEGER)),0)+1 FROM alquileres").fetchone()[0]
        codigo = f"A{numero:03d}"
        db.execute("INSERT INTO alquileres VALUES (?,?,?,?,?,?)", (codigo, id_cliente, id_scooter, desde, hasta, horas))
        db.execute("INSERT INTO pagos VALUES (?,?,?,NULL,NULL,'pendiente')",
                   (f"P{numero:03d}", codigo, horas * scooter["tarifa_hora_soles"]))
        return {"mensaje": "Alquiler registrado", "id_alquiler": codigo}


def registrar_pago(id_alquiler: str, monto: int, metodo: str) -> dict:
    """Liquida un alquiler por su monto total mediante Yape, Plin, Tarjeta o Efectivo."""
    if metodo not in ("Yape", "Plin", "Tarjeta", "Efectivo") or type(monto) is not int or monto <= 0:
        return {"error": "Revisa el monto y el método de pago."}
    with conexion() as db:
        db.execute("BEGIN IMMEDIATE")
        pago = db.execute("SELECT * FROM pagos WHERE id_alquiler=?", (id_alquiler,)).fetchone()
        if not pago:
            return {"error": "No existe un cobro para ese alquiler."}
        if pago["estado"] == "pagado":
            return {"mensaje": "Ese alquiler ya está pagado."}
        if pago["monto_soles"] != monto:
            return {"error": "El monto debe coincidir con el total pendiente.", "pendiente": pago["monto_soles"]}
        db.execute("UPDATE pagos SET metodo=?, fecha_pago=?, estado='pagado' WHERE id_alquiler=?",
                   (metodo, ahora().date().isoformat(), id_alquiler))
        return {"mensaje": "Pago registrado"}
