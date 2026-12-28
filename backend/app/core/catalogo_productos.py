"""Catálogo comercial compartido entre QR y formulario de administración.

No inventa tarifas ni equivalencias: solo describe lo que el cliente puede solicitar.
"""

PRODUCTOS = (
    {"id": "polarizado_nano_ceramico", "label": "Polarizado nano cerámico", "tipo": "polarizado", "tecnologia_id": None, "material": "polarizado", "tarifable": False},
    {"id": "pelicula_nano_ceramico", "label": "Película nano cerámico", "tipo": "pelicula", "tecnologia_id": None, "material": "pelicula_seguridad", "tarifable": False},
    {"id": "polarizado_high_definition", "label": "Polarizado High definition", "tipo": "polarizado", "tecnologia_id": "high_definition_premium", "material": "polarizado", "tarifable": True},
    {"id": "pelicula_high_definition", "label": "Película High definition", "tipo": "pelicula", "tecnologia_id": "high_definition_premium", "material": "pelicula_seguridad", "tarifable": True},
    {"id": "polarizado_ultra_hd", "label": "Polarizado Ultra Hd", "tipo": "polarizado", "tecnologia_id": "ultra_hd", "material": "polarizado", "tarifable": True},
    {"id": "pelicula_ultra_hd", "label": "Película Ultra Hd", "tipo": "pelicula", "tecnologia_id": "ultra_hd", "material": "pelicula_seguridad", "tarifable": True},
    {"id": "polarizado_irx", "label": "Polarizado IRX", "tipo": "polarizado", "tecnologia_id": None, "material": "polarizado", "tarifable": False},
    {"id": "pelicula_irx", "label": "Película IRX", "tipo": "pelicula", "tecnologia_id": None, "material": "pelicula_seguridad", "tarifable": False},
    {"id": "polarizado_color_stable_3m", "label": "Polarizado Color Stable 3M", "tipo": "polarizado", "tecnologia_id": "color_stable", "material": "polarizado", "tarifable": True},
    {"id": "pelicula_color_stable_3m", "label": "Película Color Stable 3M", "tipo": "pelicula", "tecnologia_id": "color_stable", "material": "pelicula_seguridad", "tarifable": True},
    {"id": "polarizado_ceramic_ir_3m", "label": "Polarizado Ceramic IR 3M", "tipo": "polarizado", "tecnologia_id": "ceramic_ir", "material": "polarizado", "tarifable": True},
    {"id": "pelicula_ceramic_ir_3m", "label": "Película Ceramic IR 3M", "tipo": "pelicula", "tecnologia_id": "ceramic_ir", "material": "pelicula_seguridad", "tarifable": True},
    {"id": "laminado_semi_blindaje", "label": "Laminado Semi-blindaje", "tipo": "servicio", "tecnologia_id": None, "material": None, "tarifable": False},
    {"id": "ppf", "label": "PPF", "tipo": "servicio", "tecnologia_id": None, "material": None, "tarifable": False},
    {"id": "wrap", "label": "Wrap", "tipo": "servicio", "tecnologia_id": None, "material": None, "tarifable": False},
    {"id": "winshield", "label": "Winshield", "tipo": "servicio", "tecnologia_id": None, "material": None, "tarifable": False},
)

POR_LABEL = {p["label"]: p for p in PRODUCTOS}
POR_ID = {p["id"]: p for p in PRODUCTOS}
LABELS = [p["label"] for p in PRODUCTOS]


def normalizar_producto(valor: str) -> dict | None:
    return POR_ID.get(valor) or POR_LABEL.get(valor)


def es_producto_instalable(label: str) -> bool:
    p = normalizar_producto(label)
    return bool(p and p["tipo"] in {"polarizado", "pelicula"})


def catalogo_response() -> list[dict]:
    return [dict(p) for p in PRODUCTOS]
