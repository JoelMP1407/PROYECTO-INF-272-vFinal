# controllers/reportes_controller.py
# Reportes gerenciales del gimnasio, en PDF (y Excel para casilleros):
#
# 1) Reporte de Ocupación de Casilleros:
#    plano/lista de casilleros, estado de uso (Ocupado/Libre) y socio
#    responsable. Disponible en PDF y Excel.
#
# 2) Agenda Diaria de Sesiones Personalizadas:
#    detalle de horarios, montos y recepcionista que concretó el
#    servicio, para una fecha dada. Disponible en PDF.
#
# Acceso: cualquier rol que tenga permiso "view" sobre la entidad
# correspondiente (casillero / ofrece_sesion) según permissions.py.

import io
import re
from datetime import date, datetime

from flask import (
    Blueprint, render_template, request, redirect, url_for, flash, abort, send_file
)

from models import db
from auth import get_current_user
from permissions import can

reportes_bp = Blueprint("reportes", __name__, url_prefix="/reportes")


# ---------- Seguridad ----------

@reportes_bp.before_request
def _require_login():
    if not get_current_user():
        flash("Debes iniciar sesión para continuar.", "warning")
        return redirect(url_for("auth.login"))


def _current_role():
    return get_current_user()["rol"]


def _forbid_unless_can(entity_key):
    if not can(_current_role(), entity_key, "view"):
        abort(403)


def _parse_fecha(raw):
    if raw:
        try:
            return datetime.strptime(raw, "%Y-%m-%d").date()
        except ValueError:
            pass
    return date.today()


def _forbid_unless_role(*roles):
    if _current_role() not in roles:
        abort(403)


# =====================================================================
# Catálogo maestro de reportes (para la pestaña "Reportes")
# =====================================================================
# Cada entrada describe un reporte disponible en el sistema y con qué
# permiso se controla su visibilidad en el listado:
#   - "entity": se reutiliza permissions.can(rol, entity, "view")
#   - "roles": lista explícita de roles permitidos (para reportes que
#              exponen datos de varios clientes/trabajadores a la vez,
#              donde el permiso de la entidad no alcanza a filtrar bien)

REPORTS = [
    {
        "grupo": "Casilleros y Sesiones",
        "titulo": "Reporte de Ocupación de Casilleros",
        "descripcion": "Plano/lista de casilleros, estado de uso (ocupado/libre) y socio responsable.",
        "formatos": ["PDF", "Excel"],
        "entity": "casillero",
        "endpoint": "reportes.reporte_casilleros",
    },
    {
        "grupo": "Casilleros y Sesiones",
        "titulo": "Agenda Diaria de Sesiones Personalizadas",
        "descripcion": "Horarios, montos y recepcionista que concretó cada sesión, para una fecha dada.",
        "formatos": ["PDF"],
        "entity": "ofrece_sesion",
        "endpoint": "reportes.reporte_sesiones",
    },
    {
        "grupo": "Clientes e Instructores",
        "titulo": "Reporte de Expediente Clínico de Clientes",
        "descripcion": "Detalle de salud, peso, altura e instructor a cargo de cada cliente.",
        "formatos": ["PDF"],
        "entity": "cliente",
        "endpoint": "reportes.reporte_expediente_clinico",
    },
    {
        "grupo": "Clientes e Instructores",
        "titulo": "Reporte de Carga de Trabajo de Instructores",
        "descripcion": "Resumen de alumnos asignados por entrenador.",
        "formatos": ["Excel"],
        "entity": "instructor",
        "endpoint": "reportes.reporte_carga_instructores",
    },
    {
        "grupo": "Caja y Cobranza",
        "titulo": "Reporte de Cierre Diario de Caja",
        "descripcion": "Resumen de ingresos detallado por recepcionista y número de caja, para una fecha dada.",
        "formatos": ["PDF", "Excel"],
        "entity": "vende",
        "endpoint": "reportes.reporte_cierre_caja",
    },
    {
        "grupo": "Caja y Cobranza",
        "titulo": "Reporte de Morosidad y Vencimientos",
        "descripcion": "Clientes con fecha de vencimiento de membresía expirada, para control de acceso.",
        "formatos": ["PDF"],
        "roles": ["ADMIN", "RECEPCIONISTA"],
        "endpoint": "reportes.reporte_morosidad",
    },
    {
        "grupo": "Mantenimiento e Instalaciones",
        "titulo": "Reporte de Inventario Físico de Maquinaria",
        "descripcion": "Listado completo de máquinas por área, marca y estado.",
        "formatos": ["Excel"],
        "entity": "maquina",
        "endpoint": "reportes.reporte_inventario_maquinaria",
    },
    {
        "grupo": "Mantenimiento e Instalaciones",
        "titulo": "Reporte de Asignación y Equipamiento de Mantenimiento",
        "descripcion": "Resumen del personal técnico, áreas asignadas y materiales a cargo.",
        "formatos": ["PDF"],
        "entity": "material_mantenimiento",
        "endpoint": "reportes.reporte_mantenimiento_asignacion",
    },
    {
        "grupo": "Actividades y Clases",
        "titulo": "Reporte de Planilla de Asistencia a Clases",
        "descripcion": "Hoja de control con espacio de firma de los clientes inscritos por actividad.",
        "formatos": ["PDF"],
        "roles": ["ADMIN", "INSTRUCTOR"],
        "endpoint": "reportes.reporte_asistencia_clases",
    },
    {
        "grupo": "Actividades y Clases",
        "titulo": "Reporte Estadístico de Concurrencia a Actividades",
        "descripcion": "Porcentajes de ocupación por disciplina y horario.",
        "formatos": ["Excel"],
        "entity": "actividad",
        "endpoint": "reportes.reporte_concurrencia_actividades",
    },
    {
        "grupo": "Tienda y Suplementos",
        "titulo": "Reporte de Ventas de la Tienda",
        "descripcion": "Comprobante/resumen de ventas por producto, fecha y recepcionista.",
        "formatos": ["PDF", "Excel"],
        "entity": "vende",
        "endpoint": "reportes.reporte_ventas_tienda",
    },
    {
        "grupo": "Tienda y Suplementos",
        "titulo": "Catálogo Oficial de Productos y Precios",
        "descripcion": "Lista de suplementos con peso y tarifa, lista para exhibición en recepción.",
        "formatos": ["PDF"],
        "entity": "suplemento",
        "endpoint": "reportes.reporte_catalogo_productos",
    },
    {
        "grupo": "Recursos Humanos",
        "titulo": "Reporte de Masa Salarial por Turno",
        "descripcion": "Sueldos agrupados por turno (Mañana/Tarde/Noche) según la hora de entrada de cada trabajador.",
        "formatos": ["PDF", "Excel"],
        "entity": "trabajador",
        "endpoint": "reportes.reporte_masa_salarial",
    },
    {
        "grupo": "Recursos Humanos",
        "titulo": "Directorio Telefónico",
        "descripcion": "Listado de contactos con un registro por cada teléfono registrado.",
        "formatos": ["PDF", "Excel"],
        "entity": "fono_persona",
        "endpoint": "reportes.reporte_directorio_telefonico",
    },
]


def _report_visible(rol, rep):
    if "roles" in rep:
        return rol in rep["roles"]
    return can(rol, rep["entity"], "view")


@reportes_bp.route("/")
def reportes_index():
    rol = _current_role()
    visibles = [r for r in REPORTS if _report_visible(rol, r)]

    grupos = []
    vistos = set()
    for r in visibles:
        if r["grupo"] not in vistos:
            vistos.add(r["grupo"])
            grupos.append(r["grupo"])

    numero = 1
    reportes_numerados = []
    for grupo in grupos:
        for r in visibles:
            if r["grupo"] == grupo:
                reportes_numerados.append({**r, "numero": numero})
                numero += 1

    return render_template(
        "reportes_index.html",
        grupos=grupos,
        reportes=reportes_numerados,
    )


# =====================================================================
# 1) Reporte de Ocupación de Casilleros
# =====================================================================

def _query_casilleros():
    sql = """
        SELECT c.ID_CASILLERO,
               c.TAMANIO,
               c.CI,
               p.NOMBRE || ' ' || p.PATERNO ||
                   CASE WHEN p.MATERNO IS NOT NULL THEN ' ' || p.MATERNO ELSE '' END AS SOCIO
        FROM CASILLERO c
        LEFT JOIN PERSONA p ON c.CI = p.CI
        ORDER BY c.ID_CASILLERO
    """
    _, rows, _ = db.run_query(sql)
    for r in rows:
        r["ESTADO"] = "Ocupado" if r.get("CI") is not None else "Libre"
        r["SOCIO"] = r.get("SOCIO") or "-"
    return rows


@reportes_bp.route("/casilleros")
def reporte_casilleros():
    _forbid_unless_can("casillero")
    rows = _query_casilleros()
    total = len(rows)
    ocupados = sum(1 for r in rows if r["ESTADO"] == "Ocupado")
    return render_template(
        "reporte_casilleros.html",
        rows=rows,
        total=total,
        ocupados=ocupados,
        libres=total - ocupados,
    )


@reportes_bp.route("/casilleros/pdf")
def reporte_casilleros_pdf():
    _forbid_unless_can("casillero")
    rows = _query_casilleros()
    buf = _pdf_casilleros(rows)
    return send_file(
        buf,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"reporte_casilleros_{date.today().isoformat()}.pdf",
    )


@reportes_bp.route("/casilleros/excel")
def reporte_casilleros_excel():
    _forbid_unless_can("casillero")
    rows = _query_casilleros()
    buf = _excel_casilleros(rows)
    return send_file(
        buf,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=f"reporte_casilleros_{date.today().isoformat()}.xlsx",
    )


# =====================================================================
# 2) Agenda Diaria de Sesiones Personalizadas
# =====================================================================

def _query_sesiones(fecha):
    sql = """
            SELECT o.ID_OFRECE,
                o.HORA,
                o.COSTO,
                o.FECHA,
                pc.NOMBRE || ' ' || pc.PATERNO AS CLIENTE,
                pr.NOMBRE || ' ' || pr.PATERNO AS RECEPCIONISTA
            FROM OFRECE_SESION o
            LEFT JOIN PERSONA pc ON o.CI_C = pc.CI
            LEFT JOIN PERSONA pr ON o.CI_R = pr.CI
            WHERE o.FECHA = :fecha
            ORDER BY o.HORA
    """
    _, rows, _ = db.run_query(sql, {"fecha": fecha})
    return rows


@reportes_bp.route("/sesiones")
def reporte_sesiones():
    _forbid_unless_can("ofrece_sesion")
    fecha = _parse_fecha(request.args.get("fecha"))
    rows = _query_sesiones(fecha)
    total_monto = sum(float(r["COSTO"]) for r in rows if r.get("COSTO") is not None)
    return render_template(
        "reporte_sesiones.html",
        rows=rows,
        fecha=fecha,
        total_monto=total_monto,
    )


@reportes_bp.route("/sesiones/pdf")
def reporte_sesiones_pdf():
    _forbid_unless_can("ofrece_sesion")
    fecha = _parse_fecha(request.args.get("fecha"))
    rows = _query_sesiones(fecha)
    buf = _pdf_sesiones(rows, fecha)
    return send_file(
        buf,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"agenda_sesiones_{fecha.isoformat()}.pdf",
    )


# =====================================================================
# 3) Reporte de Expediente Clínico de Clientes
# =====================================================================

def _query_expediente_clinico(rol, ci_propio=None):
    sql = """
        SELECT p.CI,
               p.NOMBRE || ' ' || p.PATERNO ||
                   CASE WHEN p.MATERNO IS NOT NULL THEN ' ' || p.MATERNO ELSE '' END AS CLIENTE,
               c.PESO,
               c.ALTURA,
               pi.NOMBRE || ' ' || pi.PATERNO AS INSTRUCTOR,
               (SELECT LISTAGG(cm.CONDICION_MEDICA, ', ') WITHIN GROUP (ORDER BY cm.ID_CONDICION)
                  FROM CONDICION_MEDICA_CLIENTE cm WHERE cm.CI = c.CI) AS CONDICIONES
        FROM CLIENTE c
        JOIN PERSONA p ON c.CI = p.CI
        LEFT JOIN INSTRUCTOR i ON c.CI_ENTRENADOR = i.CI
        LEFT JOIN PERSONA pi ON i.CI = pi.CI
        {where}
        ORDER BY p.PATERNO, p.NOMBRE
    """
    params = {}
    where = ""
    if rol == "CLIENTE":
        where = "WHERE c.CI = :ci"
        params["ci"] = ci_propio
    _, rows, _ = db.run_query(sql.format(where=where), params)
    for r in rows:
        if r.get("PESO") is not None and r.get("ALTURA"):
            try:
                r["IMC"] = round(float(r["PESO"]) / (float(r["ALTURA"]) ** 2), 1)
            except ZeroDivisionError:
                r["IMC"] = None
        else:
            r["IMC"] = None
        r["CONDICIONES"] = r.get("CONDICIONES") or "Sin condiciones registradas"
        r["INSTRUCTOR"] = r.get("INSTRUCTOR") or "Sin asignar"
    return rows


@reportes_bp.route("/expediente-clinico")
def reporte_expediente_clinico():
    _forbid_unless_can("cliente")
    rol = _current_role()
    ci_propio = get_current_user()["ci"] if rol == "CLIENTE" else None
    rows = _query_expediente_clinico(rol, ci_propio)
    return render_template("reporte_expediente_clinico.html", rows=rows)


@reportes_bp.route("/expediente-clinico/pdf")
def reporte_expediente_clinico_pdf():
    _forbid_unless_can("cliente")
    rol = _current_role()
    ci_propio = get_current_user()["ci"] if rol == "CLIENTE" else None
    rows = _query_expediente_clinico(rol, ci_propio)
    buf = _pdf_expediente_clinico(rows)
    return send_file(
        buf, mimetype="application/pdf", as_attachment=True,
        download_name=f"expediente_clinico_{date.today().isoformat()}.pdf",
    )


# =====================================================================
# 4) Reporte de Carga de Trabajo de Instructores
# =====================================================================

def _query_carga_instructores():
    sql = """
        SELECT i.CI,
               p.NOMBRE || ' ' || p.PATERNO AS INSTRUCTOR,
               i.CERTIFICACION,
               i.ANIOS_EXPERIENCIA,
               COUNT(c.CI) AS NUM_CLIENTES
        FROM INSTRUCTOR i
        JOIN PERSONA p ON i.CI = p.CI
        LEFT JOIN CLIENTE c ON c.CI_ENTRENADOR = i.CI
        GROUP BY i.CI, p.NOMBRE, p.PATERNO, i.CERTIFICACION, i.ANIOS_EXPERIENCIA
        ORDER BY NUM_CLIENTES DESC, INSTRUCTOR
    """
    _, rows, _ = db.run_query(sql)
    for r in rows:
        r["CERTIFICACION"] = r.get("CERTIFICACION") or "-"
    return rows


@reportes_bp.route("/carga-instructores")
def reporte_carga_instructores():
    _forbid_unless_can("instructor")
    rows = _query_carga_instructores()
    return render_template("reporte_carga_instructores.html", rows=rows)


@reportes_bp.route("/carga-instructores/excel")
def reporte_carga_instructores_excel():
    _forbid_unless_can("instructor")
    rows = _query_carga_instructores()
    buf = _excel_carga_instructores(rows)
    return send_file(
        buf, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=f"carga_instructores_{date.today().isoformat()}.xlsx",
    )


# =====================================================================
# 5) Reporte de Cierre Diario de Caja
# =====================================================================

def _query_cierre_caja(fecha):
    sql = """
        SELECT r.CI, r.NRO_CAJA,
               p.NOMBRE || ' ' || p.PATERNO AS RECEPCIONISTA,
               'Venta de producto' AS CONCEPTO, s.PRECIO AS MONTO
        FROM VENDE v
        JOIN RECEPCIONISTA r ON v.CI = r.CI
        JOIN PERSONA p ON r.CI = p.CI
        JOIN SUPLEMENTO s ON v.ID_SUPLEMENTO = s.ID_SUPLEMENTO
        WHERE v.FECHA_VENTA = :fecha

        UNION ALL

        SELECT r.CI, r.NRO_CAJA,
               p.NOMBRE || ' ' || p.PATERNO AS RECEPCIONISTA,
               'Sesión personalizada' AS CONCEPTO, o.COSTO AS MONTO
        FROM OFRECE_SESION o
        JOIN RECEPCIONISTA r ON o.CI_R = r.CI
        JOIN PERSONA p ON r.CI = p.CI
        WHERE o.FECHA = :fecha

        UNION ALL

        SELECT r.CI, r.NRO_CAJA,
               p.NOMBRE || ' ' || p.PATERNO AS RECEPCIONISTA,
               'Pago de membresía' AS CONCEPTO, mb.PRECIO AS MONTO
        FROM PAGA pg
        JOIN MEMBRESIA mb ON pg.ID_MEMBRESIA = mb.ID_MEMBRESIA
        JOIN RECEPCIONISTA r ON mb.CI = r.CI
        JOIN PERSONA p ON r.CI = p.CI
        WHERE pg.FECHA_INI = :fecha
    """
    _, rows, _ = db.run_query(sql, {"fecha": fecha})

    resumen = {}
    for r in rows:
        clave = (r["CI"], r["NRO_CAJA"], r["RECEPCIONISTA"])
        agg = resumen.setdefault(clave, {
            "CI": r["CI"], "NRO_CAJA": r["NRO_CAJA"], "RECEPCIONISTA": r["RECEPCIONISTA"],
            "NUM_TRANSACCIONES": 0, "TOTAL": 0.0,
        })
        monto = float(r["MONTO"]) if r.get("MONTO") is not None else 0.0
        agg["NUM_TRANSACCIONES"] += 1
        agg["TOTAL"] += monto

    return list(resumen.values()), rows


@reportes_bp.route("/cierre-caja")
def reporte_cierre_caja():
    _forbid_unless_can("vende")
    fecha = _parse_fecha(request.args.get("fecha"))
    resumen, detalle = _query_cierre_caja(fecha)
    total_general = sum(r["TOTAL"] for r in resumen)
    return render_template(
        "reporte_cierre_caja.html",
        fecha=fecha, resumen=resumen, detalle=detalle, total_general=total_general,
    )


@reportes_bp.route("/cierre-caja/pdf")
def reporte_cierre_caja_pdf():
    _forbid_unless_can("vende")
    fecha = _parse_fecha(request.args.get("fecha"))
    resumen, detalle = _query_cierre_caja(fecha)
    buf = _pdf_cierre_caja(resumen, detalle, fecha)
    return send_file(
        buf, mimetype="application/pdf", as_attachment=True,
        download_name=f"cierre_caja_{fecha.isoformat()}.pdf",
    )


@reportes_bp.route("/cierre-caja/excel")
def reporte_cierre_caja_excel():
    _forbid_unless_can("vende")
    fecha = _parse_fecha(request.args.get("fecha"))
    resumen, detalle = _query_cierre_caja(fecha)
    buf = _excel_cierre_caja(resumen, detalle, fecha)
    return send_file(
        buf, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=f"cierre_caja_{fecha.isoformat()}.xlsx",
    )


# =====================================================================
# 6) Reporte de Morosidad y Vencimientos
# =====================================================================

def _query_morosidad():
    sql = """
        SELECT p.CI,
               p.NOMBRE || ' ' || p.PATERNO AS CLIENTE,
               mb.TIPO AS MEMBRESIA,
               pg.FECHA_INI, pg.FECHA_FIN,
               TRUNC(SYSDATE) - TRUNC(pg.FECHA_FIN) AS DIAS_VENCIDO
        FROM PAGA pg
        JOIN CLIENTE c ON pg.CI_CLIENTE = c.CI
        JOIN PERSONA p ON c.CI = p.CI
        JOIN MEMBRESIA mb ON pg.ID_MEMBRESIA = mb.ID_MEMBRESIA
        WHERE pg.FECHA_FIN = (
            SELECT MAX(pg2.FECHA_FIN) FROM PAGA pg2 WHERE pg2.CI_CLIENTE = pg.CI_CLIENTE
        )
        AND pg.FECHA_FIN < TRUNC(SYSDATE)
        ORDER BY DIAS_VENCIDO DESC
    """
    _, rows, _ = db.run_query(sql)
    return rows


@reportes_bp.route("/morosidad")
def reporte_morosidad():
    _forbid_unless_role("ADMIN", "RECEPCIONISTA")
    rows = _query_morosidad()
    return render_template("reporte_morosidad.html", rows=rows)


@reportes_bp.route("/morosidad/pdf")
def reporte_morosidad_pdf():
    _forbid_unless_role("ADMIN", "RECEPCIONISTA")
    rows = _query_morosidad()
    buf = _pdf_morosidad(rows)
    return send_file(
        buf, mimetype="application/pdf", as_attachment=True,
        download_name=f"morosidad_{date.today().isoformat()}.pdf",
    )


# =====================================================================
# 7) Reporte de Inventario Físico de Maquinaria
# =====================================================================
# Nota: el esquema no registra un campo de "estado" para cada máquina;
# se asume "Operativa" para todas hasta que exista dicha columna.

def _query_inventario_maquinaria():
    sql = """
        SELECT m.ID_MAQUINA, m.NOMBRE, m.MARCA, m.MUSCULO_OBJETIVO,
               a.DESCRIPCION AS AREA
        FROM MAQUINA m
        LEFT JOIN AREA a ON m.ID_AREA = a.ID_AREA
        ORDER BY a.DESCRIPCION NULLS LAST, m.NOMBRE
    """
    _, rows, _ = db.run_query(sql)
    for r in rows:
        r["AREA"] = r.get("AREA") or "Sin área asignada"
        r["MARCA"] = r.get("MARCA") or "-"
        r["ESTADO"] = "Operativa"
    return rows


@reportes_bp.route("/inventario-maquinaria")
def reporte_inventario_maquinaria():
    _forbid_unless_can("maquina")
    rows = _query_inventario_maquinaria()
    return render_template("reporte_inventario_maquinaria.html", rows=rows)


@reportes_bp.route("/inventario-maquinaria/excel")
def reporte_inventario_maquinaria_excel():
    _forbid_unless_can("maquina")
    rows = _query_inventario_maquinaria()
    buf = _excel_inventario_maquinaria(rows)
    return send_file(
        buf, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=f"inventario_maquinaria_{date.today().isoformat()}.xlsx",
    )


# =====================================================================
# 8) Reporte de Asignación y Equipamiento de Mantenimiento
# =====================================================================

def _query_mantenimiento_asignacion():
    sql = """
        SELECT p.CI,
               p.NOMBRE || ' ' || p.PATERNO AS TECNICO,
               t.ENTRADA, t.SALIDA,
               (SELECT COUNT(*) FROM MATERIAL_MANTENIMIENTO mm WHERE mm.CI = m.CI) AS NUM_MATERIALES,
               (SELECT LISTAGG(mm.MATERIAL, ', ') WITHIN GROUP (ORDER BY mm.ID_MATERIAL_MANTENIMIENTO)
                  FROM MATERIAL_MANTENIMIENTO mm WHERE mm.CI = m.CI) AS MATERIALES,
               (SELECT LISTAGG(a.DESCRIPCION, ', ') WITHIN GROUP (ORDER BY a.ID_AREA)
                  FROM MANTIENE mt JOIN AREA a ON mt.ID_AREA = a.ID_AREA WHERE mt.CI = m.CI) AS AREAS_ASIGNADAS
        FROM MANTENIMIENTO m
        JOIN TRABAJADOR t ON m.CI = t.CI
        JOIN PERSONA p ON t.CI = p.CI
        ORDER BY p.PATERNO, p.NOMBRE
    """
    _, rows, _ = db.run_query(sql)
    for r in rows:
        r["MATERIALES"] = r.get("MATERIALES") or "Sin materiales asignados"
        r["AREAS_ASIGNADAS"] = r.get("AREAS_ASIGNADAS") or "Sin áreas asignadas"
    return rows


@reportes_bp.route("/mantenimiento-asignacion")
def reporte_mantenimiento_asignacion():
    _forbid_unless_can("material_mantenimiento")
    rows = _query_mantenimiento_asignacion()
    return render_template("reporte_mantenimiento_asignacion.html", rows=rows)


@reportes_bp.route("/mantenimiento-asignacion/pdf")
def reporte_mantenimiento_asignacion_pdf():
    _forbid_unless_can("material_mantenimiento")
    rows = _query_mantenimiento_asignacion()
    buf = _pdf_mantenimiento_asignacion(rows)
    return send_file(
        buf, mimetype="application/pdf", as_attachment=True,
        download_name=f"mantenimiento_asignacion_{date.today().isoformat()}.pdf",
    )


# =====================================================================
# 9) Reporte de Planilla de Asistencia a Clases
# =====================================================================

def _query_asistencia_clases(id_actividad=None):
    sql = """
        SELECT act.ID_ACTIVIDAD, act.NOMBRE AS ACTIVIDAD,
               p.CI, p.NOMBRE || ' ' || p.PATERNO AS CLIENTE
        FROM ASISTE asi
        JOIN ACTIVIDAD act ON asi.ID_ACTIVIDAD = act.ID_ACTIVIDAD
        JOIN CLIENTE c ON asi.CI = c.CI
        JOIN PERSONA p ON c.CI = p.CI
        {where}
        ORDER BY act.NOMBRE, p.PATERNO, p.NOMBRE
    """
    params = {}
    where = ""
    if id_actividad:
        where = "WHERE act.ID_ACTIVIDAD = :id_actividad"
        params["id_actividad"] = id_actividad
    _, rows, _ = db.run_query(sql.format(where=where), params)
    return rows


def _query_actividades_catalogo():
    _, rows, _ = db.run_query("SELECT ID_ACTIVIDAD, NOMBRE FROM ACTIVIDAD ORDER BY NOMBRE")
    return rows


@reportes_bp.route("/asistencia-clases")
def reporte_asistencia_clases():
    _forbid_unless_role("ADMIN", "INSTRUCTOR")
    id_actividad = request.args.get("actividad_id", type=int)
    rows = _query_asistencia_clases(id_actividad)
    actividades = _query_actividades_catalogo()
    return render_template(
        "reporte_asistencia_clases.html",
        rows=rows, actividades=actividades, id_actividad=id_actividad,
    )


@reportes_bp.route("/asistencia-clases/pdf")
def reporte_asistencia_clases_pdf():
    _forbid_unless_role("ADMIN", "INSTRUCTOR")
    id_actividad = request.args.get("actividad_id", type=int)
    rows = _query_asistencia_clases(id_actividad)
    buf = _pdf_asistencia_clases(rows)
    return send_file(
        buf, mimetype="application/pdf", as_attachment=True,
        download_name=f"planilla_asistencia_{date.today().isoformat()}.pdf",
    )


# =====================================================================
# 10) Reporte Estadístico de Concurrencia a Actividades
# =====================================================================

def _query_concurrencia_actividades():
    sql = """
        SELECT act.ID_ACTIVIDAD, act.NOMBRE, act.CAPACIDAD,
               a.DESCRIPCION AS AREA,
               (SELECT COUNT(*) FROM ASISTE asi WHERE asi.ID_ACTIVIDAD = act.ID_ACTIVIDAD) AS INSCRITOS,
               (SELECT LISTAGG(o.HORA, ', ') WITHIN GROUP (ORDER BY o.HORA)
                  FROM ORGANIZA o WHERE o.ID_ACTIVIDAD = act.ID_ACTIVIDAD) AS HORARIOS
        FROM ACTIVIDAD act
        LEFT JOIN AREA a ON act.ID_AREA = a.ID_AREA
        ORDER BY act.NOMBRE
    """
    _, rows, _ = db.run_query(sql)
    for r in rows:
        r["AREA"] = r.get("AREA") or "-"
        r["HORARIOS"] = r.get("HORARIOS") or "Sin horario definido"
        if r.get("CAPACIDAD"):
            r["OCUPACION_PCT"] = round((r["INSCRITOS"] or 0) / float(r["CAPACIDAD"]) * 100, 1)
        else:
            r["OCUPACION_PCT"] = None
    return rows


@reportes_bp.route("/concurrencia-actividades")
def reporte_concurrencia_actividades():
    _forbid_unless_can("actividad")
    rows = _query_concurrencia_actividades()
    return render_template("reporte_concurrencia_actividades.html", rows=rows)


@reportes_bp.route("/concurrencia-actividades/excel")
def reporte_concurrencia_actividades_excel():
    _forbid_unless_can("actividad")
    rows = _query_concurrencia_actividades()
    buf = _excel_concurrencia_actividades(rows)
    return send_file(
        buf, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=f"concurrencia_actividades_{date.today().isoformat()}.xlsx",
    )


# =====================================================================
# 11) Reporte de Ventas de la Tienda
# =====================================================================

def _query_ventas_tienda(fecha=None):
    sql = """
        SELECT v.ID_VENDE, v.FECHA_VENTA, s.NOMBRE AS PRODUCTO, s.PRECIO,
               p.NOMBRE || ' ' || p.PATERNO AS RECEPCIONISTA
        FROM VENDE v
        JOIN SUPLEMENTO s ON v.ID_SUPLEMENTO = s.ID_SUPLEMENTO
        LEFT JOIN RECEPCIONISTA r ON v.CI = r.CI
        LEFT JOIN PERSONA p ON r.CI = p.CI
        {where}
        ORDER BY v.FECHA_VENTA DESC, v.ID_VENDE DESC
    """
    params = {}
    where = ""
    if fecha:
        where = "WHERE v.FECHA_VENTA = :fecha"
        params["fecha"] = fecha
    _, rows, _ = db.run_query(sql.format(where=where), params)
    for r in rows:
        r["RECEPCIONISTA"] = r.get("RECEPCIONISTA") or "-"
    return rows


@reportes_bp.route("/ventas-tienda")
def reporte_ventas_tienda():
    _forbid_unless_can("vende")
    raw_fecha = request.args.get("fecha")
    fecha = _parse_fecha(raw_fecha) if raw_fecha else None
    rows = _query_ventas_tienda(fecha)
    total = sum(float(r["PRECIO"]) for r in rows if r.get("PRECIO") is not None)
    return render_template("reporte_ventas_tienda.html", rows=rows, fecha=fecha, total=total)


@reportes_bp.route("/ventas-tienda/pdf")
def reporte_ventas_tienda_pdf():
    _forbid_unless_can("vende")
    raw_fecha = request.args.get("fecha")
    fecha = _parse_fecha(raw_fecha) if raw_fecha else None
    rows = _query_ventas_tienda(fecha)
    buf = _pdf_ventas_tienda(rows, fecha)
    return send_file(
        buf, mimetype="application/pdf", as_attachment=True,
        download_name=f"ventas_tienda_{date.today().isoformat()}.pdf",
    )


@reportes_bp.route("/ventas-tienda/excel")
def reporte_ventas_tienda_excel():
    _forbid_unless_can("vende")
    raw_fecha = request.args.get("fecha")
    fecha = _parse_fecha(raw_fecha) if raw_fecha else None
    rows = _query_ventas_tienda(fecha)
    buf = _excel_ventas_tienda(rows)
    return send_file(
        buf, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=f"ventas_tienda_{date.today().isoformat()}.xlsx",
    )


# =====================================================================
# 12) Catálogo Oficial de Productos y Precios
# =====================================================================

def _query_catalogo_productos():
    sql = "SELECT ID_SUPLEMENTO, NOMBRE, PESO, PRECIO FROM SUPLEMENTO ORDER BY NOMBRE"
    _, rows, _ = db.run_query(sql)
    for r in rows:
        r["PESO_FMT"] = f"{r['PESO']:g} g" if r.get("PESO") is not None else "-"
        r["PRECIO_FMT"] = f"Bs {float(r['PRECIO']):,.2f}" if r.get("PRECIO") is not None else "-"
    return rows


@reportes_bp.route("/catalogo-productos")
def reporte_catalogo_productos():
    _forbid_unless_can("suplemento")
    rows = _query_catalogo_productos()
    return render_template("reporte_catalogo_productos.html", rows=rows)


@reportes_bp.route("/catalogo-productos/pdf")
def reporte_catalogo_productos_pdf():
    _forbid_unless_can("suplemento")
    rows = _query_catalogo_productos()
    buf = _pdf_catalogo_productos(rows)
    return send_file(
        buf, mimetype="application/pdf", as_attachment=True,
        download_name=f"catalogo_productos_{date.today().isoformat()}.pdf",
    )


# =====================================================================
# 13) Reporte de Masa Salarial por Turno (según hora de entrada)
# =====================================================================

ORDEN_TURNOS = ["Mañana", "Tarde", "Noche", "Sin turno definido"]


def _turno_por_entrada(entrada):
    """Clasifica a un trabajador en Mañana/Tarde/Noche según su hora de
    entrada (columna ENTRADA de TRABAJADOR, guardada como texto libre,
    p.ej. '08:00', '14:30', '22:00')."""
    if not entrada:
        return "Sin turno definido"
    m = re.match(r"\s*(\d{1,2})", str(entrada))
    if not m:
        return "Sin turno definido"
    hora = int(m.group(1))
    if 6 <= hora <= 11:
        return "Mañana"
    elif 12 <= hora <= 17:
        return "Tarde"
    else:
        return "Noche"


def _query_masa_salarial():
    sql = """
        SELECT t.CI, t.ENTRADA, t.SALIDA, t.SUELDO,
               p.NOMBRE || ' ' || p.PATERNO ||
                   CASE WHEN p.MATERNO IS NOT NULL THEN ' ' || p.MATERNO ELSE '' END AS TRABAJADOR
        FROM TRABAJADOR t
        JOIN PERSONA p ON t.CI = p.CI
        ORDER BY p.PATERNO, p.NOMBRE
    """
    _, rows, _ = db.run_query(sql)

    resumen = {t: {"TURNO": t, "NUM_TRABAJADORES": 0, "MASA_SALARIAL": 0.0} for t in ORDEN_TURNOS}
    for r in rows:
        r["TURNO"] = _turno_por_entrada(r.get("ENTRADA"))
        sueldo = float(r["SUELDO"]) if r.get("SUELDO") is not None else 0.0
        r["SUELDO"] = sueldo
        r["ENTRADA"] = r.get("ENTRADA") or "-"
        r["SALIDA"] = r.get("SALIDA") or "-"
        resumen[r["TURNO"]]["NUM_TRABAJADORES"] += 1
        resumen[r["TURNO"]]["MASA_SALARIAL"] += sueldo

    # Ordenar el detalle por turno (en el orden fijo) y luego por nombre.
    rows.sort(key=lambda r: (ORDEN_TURNOS.index(r["TURNO"]), r["TRABAJADOR"]))
    resumen_list = [resumen[t] for t in ORDEN_TURNOS if resumen[t]["NUM_TRABAJADORES"] > 0]
    return resumen_list, rows


@reportes_bp.route("/masa-salarial")
def reporte_masa_salarial():
    _forbid_unless_can("trabajador")
    resumen, detalle = _query_masa_salarial()
    total_general = sum(r["MASA_SALARIAL"] for r in resumen)
    return render_template(
        "reporte_masa_salarial.html",
        resumen=resumen,
        detalle=detalle,
        total_general=total_general,
    )


@reportes_bp.route("/masa-salarial/pdf")
def reporte_masa_salarial_pdf():
    _forbid_unless_can("trabajador")
    resumen, detalle = _query_masa_salarial()
    buf = _pdf_masa_salarial(resumen, detalle)
    return send_file(
        buf, mimetype="application/pdf", as_attachment=True,
        download_name=f"masa_salarial_{date.today().isoformat()}.pdf",
    )


@reportes_bp.route("/masa-salarial/excel")
def reporte_masa_salarial_excel():
    _forbid_unless_can("trabajador")
    resumen, detalle = _query_masa_salarial()
    buf = _excel_masa_salarial(resumen, detalle)
    return send_file(
        buf, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=f"masa_salarial_{date.today().isoformat()}.xlsx",
    )


# =====================================================================
# 14) Directorio Telefónico (un registro por teléfono)
# =====================================================================

def _query_directorio_telefonico():
    sql = """
        SELECT f.ID_FONO_PERSONA, f.FONO, p.CI,
               p.NOMBRE || ' ' || p.PATERNO ||
                   CASE WHEN p.MATERNO IS NOT NULL THEN ' ' || p.MATERNO ELSE '' END AS PERSONA,
               CASE WHEN cl.CI IS NOT NULL THEN 'Cliente'
                    WHEN tr.CI IS NOT NULL THEN 'Trabajador'
                    ELSE '-' END AS TIPO
        FROM FONO_PERSONA f
        JOIN PERSONA p ON f.CI = p.CI
        LEFT JOIN CLIENTE cl ON cl.CI = p.CI
        LEFT JOIN TRABAJADOR tr ON tr.CI = p.CI
        ORDER BY p.PATERNO, p.NOMBRE, f.FONO
    """
    _, rows, _ = db.run_query(sql)
    return rows


@reportes_bp.route("/directorio-telefonico")
def reporte_directorio_telefonico():
    _forbid_unless_can("fono_persona")
    rows = _query_directorio_telefonico()
    return render_template("reporte_directorio_telefonico.html", rows=rows)


@reportes_bp.route("/directorio-telefonico/pdf")
def reporte_directorio_telefonico_pdf():
    _forbid_unless_can("fono_persona")
    rows = _query_directorio_telefonico()
    buf = _pdf_directorio_telefonico(rows)
    return send_file(
        buf, mimetype="application/pdf", as_attachment=True,
        download_name=f"directorio_telefonico_{date.today().isoformat()}.pdf",
    )


@reportes_bp.route("/directorio-telefonico/excel")
def reporte_directorio_telefonico_excel():
    _forbid_unless_can("fono_persona")
    rows = _query_directorio_telefonico()
    buf = _excel_directorio_telefonico(rows)
    return send_file(
        buf, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=f"directorio_telefonico_{date.today().isoformat()}.xlsx",
    )


# =====================================================================
# Generadores de archivos (PDF con reportlab, Excel con openpyxl)
# =====================================================================

def _pdf_table_style():
    from reportlab.lib import colors
    from reportlab.platypus import TableStyle
    return TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#212529")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f2f2")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ])


def _pdf_casilleros(rows):
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import cm
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Table, Paragraph, Spacer

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=letter, title="Reporte de Ocupación de Casilleros",
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()
    total = len(rows)
    ocupados = sum(1 for r in rows if r["ESTADO"] == "Ocupado")

    elems = [
        Paragraph("Reporte de Ocupación de Casilleros", styles["Title"]),
        Paragraph(f"Generado el {date.today().strftime('%d/%m/%Y')}", styles["Normal"]),
        Spacer(1, 0.5 * cm),
    ]

    data = [["ID", "Tamaño", "Estado", "Socio Responsable"]]
    for r in rows:
        data.append([str(r["ID_CASILLERO"]), r.get("TAMANIO") or "-", r["ESTADO"], r["SOCIO"]])

    table = Table(data, repeatRows=1, colWidths=[2 * cm, 3.5 * cm, 3 * cm, 8 * cm])
    table.setStyle(_pdf_table_style())
    elems.append(table)

    elems.append(Spacer(1, 0.6 * cm))
    elems.append(Paragraph(
        f"Total de casilleros: {total} &nbsp;|&nbsp; Ocupados: {ocupados} &nbsp;|&nbsp; Libres: {total - ocupados}",
        styles["Normal"],
    ))

    doc.build(elems)
    buf.seek(0)
    return buf


def _excel_casilleros(rows):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment

    wb = Workbook()
    ws = wb.active
    ws.title = "Casilleros"

    headers = ["ID Casillero", "Tamaño", "Estado", "Socio Responsable"]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="212529", end_color="212529", fill_type="solid")
        cell.alignment = Alignment(horizontal="center")

    for r in rows:
        ws.append([r["ID_CASILLERO"], r.get("TAMANIO") or "-", r["ESTADO"], r["SOCIO"]])

    for col in ws.columns:
        max_len = max((len(str(c.value)) for c in col if c.value is not None), default=8)
        ws.column_dimensions[col[0].column_letter].width = max_len + 4

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def _pdf_sesiones(rows, fecha):
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import cm
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Table, Paragraph, Spacer

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=letter, title="Agenda Diaria de Sesiones Personalizadas",
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()

    elems = [
        Paragraph("Agenda Diaria de Sesiones Personalizadas", styles["Title"]),
        Paragraph(f"Fecha: {fecha.strftime('%d/%m/%Y')}", styles["Normal"]),
        Spacer(1, 0.5 * cm),
    ]

    data = [["Hora", "Cliente", "Recepcionista", "Monto (Bs)"]]
    total_monto = 0.0
    for r in rows:
        costo = float(r["COSTO"]) if r.get("COSTO") is not None else 0.0
        total_monto += costo
        data.append([
            r.get("HORA") or "-",
            r.get("CLIENTE") or "-",
            r.get("RECEPCIONISTA") or "-",
            f"{costo:,.2f}",
        ])

    table = Table(data, repeatRows=1, colWidths=[2.5 * cm, 5.5 * cm, 5.5 * cm, 3 * cm])
    table.setStyle(_pdf_table_style())
    elems.append(table)

    elems.append(Spacer(1, 0.6 * cm))
    elems.append(Paragraph(
        f"Total de sesiones: {len(rows)} &nbsp;|&nbsp; Monto total del día: Bs {total_monto:,.2f}",
        styles["Normal"],
    ))

    doc.build(elems)
    buf.seek(0)
    return buf


def _excel_headered(ws, headers):
    from openpyxl.styles import Font, PatternFill, Alignment
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="212529", end_color="212529", fill_type="solid")
        cell.alignment = Alignment(horizontal="center")


def _excel_autosize(ws):
    for col in ws.columns:
        max_len = max((len(str(c.value)) for c in col if c.value is not None), default=8)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 60)


# ---------- 3) Expediente Clínico de Clientes (PDF) ----------

def _pdf_expediente_clinico(rows):
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import cm
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Table, Paragraph, Spacer

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=letter, title="Expediente Clínico de Clientes",
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()
    small = styles["BodyText"]
    small.fontSize = 8
    small.leading = 10

    elems = [
        Paragraph("Reporte de Expediente Clínico de Clientes", styles["Title"]),
        Paragraph(f"Generado el {date.today().strftime('%d/%m/%Y')}", styles["Normal"]),
        Spacer(1, 0.5 * cm),
    ]

    data = [["Cliente", "Peso (kg)", "Altura (m)", "IMC", "Instructor", "Condiciones médicas"]]
    for r in rows:
        data.append([
            Paragraph(r.get("CLIENTE") or "-", small),
            f"{r['PESO']:.1f}" if r.get("PESO") is not None else "-",
            f"{r['ALTURA']:.2f}" if r.get("ALTURA") is not None else "-",
            f"{r['IMC']:.1f}" if r.get("IMC") is not None else "-",
            Paragraph(r.get("INSTRUCTOR") or "-", small),
            Paragraph(r.get("CONDICIONES") or "-", small),
        ])

    table = Table(data, repeatRows=1, colWidths=[3.5 * cm, 2 * cm, 2 * cm, 1.5 * cm, 3.5 * cm, 4.5 * cm])
    table.setStyle(_pdf_table_style())
    elems.append(table)
    elems.append(Spacer(1, 0.6 * cm))
    elems.append(Paragraph(f"Total de clientes: {len(rows)}", styles["Normal"]))

    doc.build(elems)
    buf.seek(0)
    return buf


# ---------- 4) Carga de Trabajo de Instructores (Excel) ----------

def _excel_carga_instructores(rows):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Carga Instructores"
    _excel_headered(ws, ["Instructor", "Certificación", "Años Experiencia", "Nro. Clientes Asignados"])
    for r in rows:
        ws.append([r["INSTRUCTOR"], r["CERTIFICACION"], r.get("ANIOS_EXPERIENCIA"), r["NUM_CLIENTES"]])
    _excel_autosize(ws)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


# ---------- 5) Cierre Diario de Caja (PDF/Excel) ----------

def _pdf_cierre_caja(resumen, detalle, fecha):
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import cm
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Table, Paragraph, Spacer

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=letter, title="Cierre Diario de Caja",
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()

    elems = [
        Paragraph("Reporte de Cierre Diario de Caja", styles["Title"]),
        Paragraph(f"Fecha: {fecha.strftime('%d/%m/%Y')}", styles["Normal"]),
        Spacer(1, 0.4 * cm),
        Paragraph("Resumen por recepcionista y caja", styles["Heading3"]),
    ]

    data = [["Caja", "Recepcionista", "Transacciones", "Total (Bs)"]]
    total_general = 0.0
    for r in resumen:
        total_general += r["TOTAL"]
        data.append([str(r["NRO_CAJA"] or "-"), r["RECEPCIONISTA"], str(r["NUM_TRANSACCIONES"]), f"{r['TOTAL']:,.2f}"])
    table = Table(data, repeatRows=1, colWidths=[2 * cm, 6 * cm, 3.5 * cm, 3.5 * cm])
    table.setStyle(_pdf_table_style())
    elems.append(table)
    elems.append(Spacer(1, 0.4 * cm))
    elems.append(Paragraph(f"Total general del día: Bs {total_general:,.2f}", styles["Normal"]))

    elems.append(Spacer(1, 0.6 * cm))
    elems.append(Paragraph("Detalle de transacciones", styles["Heading3"]))
    data2 = [["Caja", "Recepcionista", "Concepto", "Monto (Bs)"]]
    for r in detalle:
        monto = float(r["MONTO"]) if r.get("MONTO") is not None else 0.0
        data2.append([str(r["NRO_CAJA"] or "-"), r["RECEPCIONISTA"], r["CONCEPTO"], f"{monto:,.2f}"])
    table2 = Table(data2, repeatRows=1, colWidths=[2 * cm, 5 * cm, 4 * cm, 3.5 * cm])
    table2.setStyle(_pdf_table_style())
    elems.append(table2)

    doc.build(elems)
    buf.seek(0)
    return buf


def _excel_cierre_caja(resumen, detalle, fecha):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Resumen"
    ws.append([f"Cierre Diario de Caja - {fecha.strftime('%d/%m/%Y')}"])
    ws.append([])
    _excel_headered(ws, ["Nro. Caja", "Recepcionista", "Nro. Transacciones", "Total (Bs)"])
    total_general = 0.0
    for r in resumen:
        total_general += r["TOTAL"]
        ws.append([r["NRO_CAJA"], r["RECEPCIONISTA"], r["NUM_TRANSACCIONES"], round(r["TOTAL"], 2)])
    ws.append([])
    ws.append(["Total general", "", "", round(total_general, 2)])
    _excel_autosize(ws)

    ws2 = wb.create_sheet("Detalle")
    _excel_headered(ws2, ["Nro. Caja", "Recepcionista", "Concepto", "Monto (Bs)"])
    for r in detalle:
        monto = float(r["MONTO"]) if r.get("MONTO") is not None else 0.0
        ws2.append([r["NRO_CAJA"], r["RECEPCIONISTA"], r["CONCEPTO"], round(monto, 2)])
    _excel_autosize(ws2)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


# ---------- 6) Morosidad y Vencimientos (PDF) ----------

def _pdf_morosidad(rows):
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import cm
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Table, Paragraph, Spacer

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=letter, title="Morosidad y Vencimientos",
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()

    elems = [
        Paragraph("Reporte de Morosidad y Vencimientos", styles["Title"]),
        Paragraph(f"Generado el {date.today().strftime('%d/%m/%Y')} — control de acceso", styles["Normal"]),
        Spacer(1, 0.5 * cm),
    ]

    data = [["Cliente", "Membresía", "Fecha Inicio", "Fecha Vencimiento", "Días Vencido"]]
    for r in rows:
        data.append([
            r["CLIENTE"],
            r.get("MEMBRESIA") or "-",
            r["FECHA_INI"].strftime("%d/%m/%Y") if r.get("FECHA_INI") else "-",
            r["FECHA_FIN"].strftime("%d/%m/%Y") if r.get("FECHA_FIN") else "-",
            str(int(r["DIAS_VENCIDO"])) if r.get("DIAS_VENCIDO") is not None else "-",
        ])
    table = Table(data, repeatRows=1, colWidths=[5 * cm, 3.5 * cm, 3 * cm, 3 * cm, 3 * cm])
    table.setStyle(_pdf_table_style())
    elems.append(table)
    elems.append(Spacer(1, 0.6 * cm))
    elems.append(Paragraph(f"Total de clientes morosos: {len(rows)}", styles["Normal"]))

    doc.build(elems)
    buf.seek(0)
    return buf


# ---------- 7) Inventario Físico de Maquinaria (Excel) ----------

def _excel_inventario_maquinaria(rows):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Inventario Maquinaria"
    _excel_headered(ws, ["ID", "Nombre", "Marca", "Músculo Objetivo", "Área", "Estado"])
    for r in rows:
        ws.append([r["ID_MAQUINA"], r["NOMBRE"], r["MARCA"], r.get("MUSCULO_OBJETIVO") or "-", r["AREA"], r["ESTADO"]])
    _excel_autosize(ws)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


# ---------- 8) Asignación y Equipamiento de Mantenimiento (PDF) ----------

def _pdf_mantenimiento_asignacion(rows):
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import cm
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Table, Paragraph, Spacer

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=letter, title="Asignación y Equipamiento de Mantenimiento",
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()
    small = styles["BodyText"]
    small.fontSize = 8
    small.leading = 10

    elems = [
        Paragraph("Reporte de Asignación y Equipamiento de Mantenimiento", styles["Title"]),
        Paragraph(f"Generado el {date.today().strftime('%d/%m/%Y')}", styles["Normal"]),
        Spacer(1, 0.5 * cm),
    ]

    data = [["Técnico", "Horario", "Áreas Asignadas", "Nro. Materiales", "Materiales"]]
    for r in rows:
        horario = f"{r.get('ENTRADA') or '-'} a {r.get('SALIDA') or '-'}"
        data.append([
            Paragraph(r["TECNICO"], small),
            horario,
            Paragraph(r["AREAS_ASIGNADAS"], small),
            str(r["NUM_MATERIALES"]),
            Paragraph(r["MATERIALES"], small),
        ])
    table = Table(data, repeatRows=1, colWidths=[3 * cm, 2.5 * cm, 3.5 * cm, 2 * cm, 4 * cm])
    table.setStyle(_pdf_table_style())
    elems.append(table)

    doc.build(elems)
    buf.seek(0)
    return buf


# ---------- 9) Planilla de Asistencia a Clases (PDF) ----------

def _pdf_asistencia_clases(rows):
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import cm
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Table, Paragraph, Spacer

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=letter, title="Planilla de Asistencia a Clases",
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()

    elems = [
        Paragraph("Planilla de Asistencia a Clases", styles["Title"]),
        Paragraph(f"Generado el {date.today().strftime('%d/%m/%Y')}", styles["Normal"]),
        Spacer(1, 0.5 * cm),
    ]

    # Agrupar por actividad, cada una con su propia tabla y espacio de firma
    actividades = {}
    for r in rows:
        actividades.setdefault(r["ACTIVIDAD"], []).append(r)

    if not actividades:
        elems.append(Paragraph("No hay clientes inscritos para mostrar.", styles["Normal"]))

    for nombre_act, clientes in actividades.items():
        elems.append(Paragraph(nombre_act, styles["Heading3"]))
        data = [["#", "Cliente", "Firma"]]
        for idx, c in enumerate(clientes, start=1):
            data.append([str(idx), c["CLIENTE"], ""])
        table = Table(data, repeatRows=1, colWidths=[1.2 * cm, 8.3 * cm, 5 * cm])
        style = _pdf_table_style()
        table.setStyle(style)
        elems.append(table)
        elems.append(Spacer(1, 0.6 * cm))

    doc.build(elems)
    buf.seek(0)
    return buf


# ---------- 10) Estadístico de Concurrencia a Actividades (Excel) ----------

def _excel_concurrencia_actividades(rows):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Concurrencia"
    _excel_headered(ws, ["Actividad", "Área", "Horarios", "Capacidad", "Inscritos", "Ocupación (%)"])
    for r in rows:
        ws.append([
            r["NOMBRE"], r["AREA"], r["HORARIOS"], r.get("CAPACIDAD"), r["INSCRITOS"],
            r["OCUPACION_PCT"] if r["OCUPACION_PCT"] is not None else "N/D",
        ])
    _excel_autosize(ws)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


# ---------- 11) Ventas de la Tienda (PDF/Excel) ----------

def _pdf_ventas_tienda(rows, fecha):
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import cm
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Table, Paragraph, Spacer

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=letter, title="Ventas de la Tienda",
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()

    subtitulo = f"Fecha: {fecha.strftime('%d/%m/%Y')}" if fecha else "Todas las fechas"
    elems = [
        Paragraph("Reporte de Ventas de la Tienda", styles["Title"]),
        Paragraph(subtitulo, styles["Normal"]),
        Spacer(1, 0.5 * cm),
    ]

    data = [["ID Venta", "Fecha", "Producto", "Precio (Bs)", "Recepcionista"]]
    total = 0.0
    for r in rows:
        precio = float(r["PRECIO"]) if r.get("PRECIO") is not None else 0.0
        total += precio
        data.append([
            str(r["ID_VENDE"]),
            r["FECHA_VENTA"].strftime("%d/%m/%Y") if r.get("FECHA_VENTA") else "-",
            r["PRODUCTO"],
            f"{precio:,.2f}",
            r["RECEPCIONISTA"],
        ])
    table = Table(data, repeatRows=1, colWidths=[2 * cm, 2.5 * cm, 4.5 * cm, 2.5 * cm, 4.5 * cm])
    table.setStyle(_pdf_table_style())
    elems.append(table)
    elems.append(Spacer(1, 0.6 * cm))
    elems.append(Paragraph(f"Total de ventas: {len(rows)} &nbsp;|&nbsp; Monto total: Bs {total:,.2f}", styles["Normal"]))

    doc.build(elems)
    buf.seek(0)
    return buf


def _excel_ventas_tienda(rows):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Ventas Tienda"
    _excel_headered(ws, ["ID Venta", "Fecha", "Producto", "Precio (Bs)", "Recepcionista"])
    for r in rows:
        ws.append([
            r["ID_VENDE"],
            r["FECHA_VENTA"] if r.get("FECHA_VENTA") else None,
            r["PRODUCTO"],
            float(r["PRECIO"]) if r.get("PRECIO") is not None else None,
            r["RECEPCIONISTA"],
        ])
    _excel_autosize(ws)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


# ---------- 12) Catálogo Oficial de Productos y Precios (PDF) ----------

def _pdf_catalogo_productos(rows):
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import cm
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Table, Paragraph, Spacer

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=letter, title="Catálogo Oficial de Productos y Precios",
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()

    elems = [
        Paragraph("Catálogo Oficial de Productos y Precios", styles["Title"]),
        Paragraph(f"Vigente al {date.today().strftime('%d/%m/%Y')}", styles["Normal"]),
        Spacer(1, 0.5 * cm),
    ]

    data = [["Producto", "Peso", "Precio"]]
    for r in rows:
        data.append([r["NOMBRE"], r["PESO_FMT"], r["PRECIO_FMT"]])
    table = Table(data, repeatRows=1, colWidths=[7 * cm, 4 * cm, 4 * cm])
    table.setStyle(_pdf_table_style())
    elems.append(table)

    doc.build(elems)
    buf.seek(0)
    return buf


# ---------- 13) Masa Salarial por Turno (PDF/Excel) ----------

def _pdf_masa_salarial(resumen, detalle):
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import cm
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Table, Paragraph, Spacer

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=letter, title="Masa Salarial por Turno",
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()

    elems = [
        Paragraph("Reporte de Masa Salarial por Turno", styles["Title"]),
        Paragraph(f"Generado el {date.today().strftime('%d/%m/%Y')}", styles["Normal"]),
        Spacer(1, 0.5 * cm),
        Paragraph("Resumen por turno", styles["Heading3"]),
    ]

    data_resumen = [["Turno", "Nro. Trabajadores", "Masa Salarial (Bs)"]]
    for r in resumen:
        data_resumen.append([r["TURNO"], str(r["NUM_TRABAJADORES"]), f"{r['MASA_SALARIAL']:,.2f}"])
    table_resumen = Table(data_resumen, repeatRows=1, colWidths=[6 * cm, 5 * cm, 5 * cm])
    table_resumen.setStyle(_pdf_table_style())
    elems.append(table_resumen)
    elems.append(Spacer(1, 0.7 * cm))

    elems.append(Paragraph("Detalle por trabajador", styles["Heading3"]))
    data_detalle = [["Trabajador", "Entrada", "Salida", "Turno", "Sueldo (Bs)"]]
    for r in detalle:
        data_detalle.append([
            r["TRABAJADOR"], r["ENTRADA"], r["SALIDA"], r["TURNO"], f"{r['SUELDO']:,.2f}",
        ])
    table_detalle = Table(data_detalle, repeatRows=1, colWidths=[6 * cm, 2.5 * cm, 2.5 * cm, 2.5 * cm, 2.5 * cm])
    table_detalle.setStyle(_pdf_table_style())
    elems.append(table_detalle)
    elems.append(Spacer(1, 0.6 * cm))

    total_general = sum(r["MASA_SALARIAL"] for r in resumen)
    elems.append(Paragraph(
        f"Total de trabajadores: {len(detalle)} &nbsp;|&nbsp; Masa salarial total: Bs {total_general:,.2f}",
        styles["Normal"],
    ))

    doc.build(elems)
    buf.seek(0)
    return buf


def _excel_masa_salarial(resumen, detalle):
    from openpyxl import Workbook
    wb = Workbook()

    ws1 = wb.active
    ws1.title = "Resumen por Turno"
    _excel_headered(ws1, ["Turno", "Nro. Trabajadores", "Masa Salarial (Bs)"])
    for r in resumen:
        ws1.append([r["TURNO"], r["NUM_TRABAJADORES"], round(r["MASA_SALARIAL"], 2)])
    _excel_autosize(ws1)

    ws2 = wb.create_sheet("Detalle por Trabajador")
    _excel_headered(ws2, ["Trabajador", "Entrada", "Salida", "Turno", "Sueldo (Bs)"])
    for r in detalle:
        ws2.append([r["TRABAJADOR"], r["ENTRADA"], r["SALIDA"], r["TURNO"], round(r["SUELDO"], 2)])
    _excel_autosize(ws2)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


# ---------- 14) Directorio Telefónico (PDF/Excel) ----------

def _pdf_directorio_telefonico(rows):
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import cm
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Table, Paragraph, Spacer

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=letter, title="Directorio Telefónico",
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()

    elems = [
        Paragraph("Directorio Telefónico", styles["Title"]),
        Paragraph(f"Generado el {date.today().strftime('%d/%m/%Y')}", styles["Normal"]),
        Spacer(1, 0.5 * cm),
    ]

    data = [["CI", "Nombre", "Tipo", "Teléfono"]]
    for r in rows:
        data.append([str(r["CI"]), r["PERSONA"], r["TIPO"], str(r["FONO"])])
    table = Table(data, repeatRows=1, colWidths=[2.5 * cm, 6.5 * cm, 3 * cm, 3.5 * cm])
    table.setStyle(_pdf_table_style())
    elems.append(table)
    elems.append(Spacer(1, 0.6 * cm))
    elems.append(Paragraph(f"Total de teléfonos registrados: {len(rows)}", styles["Normal"]))

    doc.build(elems)
    buf.seek(0)
    return buf


def _excel_directorio_telefonico(rows):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Directorio Telefónico"
    _excel_headered(ws, ["CI", "Nombre", "Tipo", "Teléfono"])
    for r in rows:
        ws.append([r["CI"], r["PERSONA"], r["TIPO"], r["FONO"]])
    _excel_autosize(ws)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf
