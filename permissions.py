
ALL_ACTIONS = {"view", "create", "edit", "delete"}
RW = {"view", "create", "edit", "delete"}
RO = {"view"}

ROLES = ["ADMIN", "INSTRUCTOR", "RECEPCIONISTA", "MANTENIMIENTO", "CLIENTE"]

PERMISSIONS = {

    "ADMIN": {
        "*": ALL_ACTIONS,
    },

    "INSTRUCTOR": {
        "instructor": {"view", "edit"},
        "cliente": RO,
        "area": RO,
        "maquina": RO,
        "actividad": RW,
        "organiza": RW,
        "asiste": RW,
    },

    "RECEPCIONISTA": {
        "persona": RW,
        "fono_persona": RW,
        "cliente": RW,
        "membresia": RW,
        "paga": RW,
        "casillero": RW,
        "suplemento": RW,
        "compra": RW,
        "vende": RW,
        "ofrece_sesion": RW,
        "area": RO,
        "maquina": RO,
        "actividad": RO,
        "instructor": RO,
    },

    "MANTENIMIENTO": {
        "material_mantenimiento": RW,
        "mantiene": RW,
        "area": RO,
        "maquina": RO,
    },

    "CLIENTE": {
        "persona": RO,
        "cliente": RO,
        "paga": RO,
        "casillero": RO,
        "compra": RO,
        "asiste": RO,
        "ofrece_sesion": RO,
        "condicion_medica_cliente": RO,
        "membresia": RO,
        "suplemento": RO,
        "actividad": RO,
        "area": RO,
        "maquina": RO,
    },
}

OWNER_COLUMN = {
    "persona": "CI",
    "cliente": "CI",
    "paga": "CI_CLIENTE",
    "casillero": "CI",
    "compra": "CI",
    "asiste": "CI",
    "ofrece_sesion": "CI_C",
    "condicion_medica_cliente": "CI",
}


def get_entity_permissions(rol, entity_key):
    """Devuelve el set de acciones permitidas para (rol, entidad)."""
    perms = PERMISSIONS.get(rol, {})
    if "*" in perms:
        return perms["*"]
    return perms.get(entity_key, set())


def can(rol, entity_key, action):
    return action in get_entity_permissions(rol, entity_key)


def allowed_entities(rol):
    """
    Devuelve la lista de entity_key visibles para el rol (con permiso "view").
    Devuelve None si el rol tiene acceso total (ADMIN) -> el llamador debe
    interpretar None como "todas las entidades registradas".
    """
    perms = PERMISSIONS.get(rol, {})
    if "*" in perms:
        return None
    return [key for key, actions in perms.items() if "view" in actions]


def owner_column_for(entity_key):
    return OWNER_COLUMN.get(entity_key)
