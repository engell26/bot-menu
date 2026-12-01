"""Gestión del catálogo: almuerzos, especiales, entradas, principios y acompañamientos."""

from dataclasses import dataclass

from telegram import Update

from menu import DIAS, DIAS_CORTOS, parse_precio, precio_txt
from storage import CATALOGOS, ErrorDatos, limpiar
from ui import (BTN_INICIO, Ctx, al_recibir_texto, btn, dejar_de_esperar,
                en_boton, mostrar, pedir_texto, teclado)


@dataclass(frozen=True)
class Tipo:
    plural: str
    singular: str
    emoji: str
    con_descripcion: bool = False
    con_precio: bool = False


TIPOS = {
    "alm": Tipo("Almuerzos", "almuerzo", "🍽", con_descripcion=True),
    "esp": Tipo("Especiales", "especial", "⭐", con_descripcion=True, con_precio=True),
    "ent": Tipo("Entradas", "entrada", "🥣"),
    "pri": Tipo("Principios", "principio", "🍝"),
    "aco": Tipo("Acompañamientos", "acompañamiento", "🍚"),
}


def describir(t: str, item: dict) -> str:
    tipo = TIPOS[t]
    lineas = [f"{tipo.emoji} {item['nombre']}"]
    if tipo.con_descripcion:
        lineas.append(f"Descripción: {item.get('descripcion') or '—'}")
    if tipo.con_precio:
        precio = item.get("precio") or 0
        lineas.append(f"Precio: {precio_txt(precio) if precio else 'se pregunta al armar el menú'}")
        dias = item.get("dias") or []
        lineas.append("Se sugiere: " + (", ".join(DIAS[d] for d in sorted(dias)) if dias else "nunca (solo manual)"))
    return "\n".join(lineas)


def _tipo(args: list[str], i: int = 0) -> str:
    if len(args) <= i or args[i] not in TIPOS:
        raise ErrorDatos("Catálogo inválido.")
    return args[i]


def _id(args: list[str], i: int) -> int:
    try:
        return int(args[i])
    except (IndexError, ValueError):
        raise ErrorDatos("Ítem inválido.") from None


@en_boton("cat")
async def boton_catalogo(update: Update, context: Ctx, args: list[str]) -> None:
    accion = args[0] if args else ""
    try:
        if accion == "":
            await pantalla_tipos(update)
        elif accion == "l":
            await pantalla_lista(update, _tipo(args, 1))
        elif accion == "v":
            await pantalla_item(update, _tipo(args, 1), _id(args, 2))
        elif accion == "n":
            await iniciar_nuevo(update, context, _tipo(args, 1))
        elif accion == "e":
            await iniciar_edicion(update, context, _tipo(args, 1), _id(args, 2), args[3])
        elif accion == "d":
            await confirmar_borrado(update, _tipo(args, 1), _id(args, 2))
        elif accion == "D":
            await borrar(update, _tipo(args, 1), _id(args, 2))
        elif accion == "dias":
            await pantalla_dias(update, _id(args, 1), int(args[2]) if len(args) > 2 else None)
        else:
            await pantalla_tipos(update)
    except (ErrorDatos, IndexError, ValueError):
        await pantalla_tipos(update)


async def pantalla_tipos(update: Update) -> None:
    filas = [[btn(f"{t.emoji} {t.plural}", f"cat:l:{k}")] for k, t in TIPOS.items()]
    filas.append([BTN_INICIO])
    await mostrar(update, "📚 Catálogo\n\n¿Qué quieres ver o editar?", teclado(*filas))


async def pantalla_lista(update: Update, t: str, aviso: str = "") -> None:
    tipo = TIPOS[t]
    items = CATALOGOS[t].todos()
    texto = f"{tipo.emoji} {tipo.plural} ({len(items)})\n\n"
    texto += "Toca uno para editarlo o eliminarlo." if items else "Todavía no hay ninguno."
    if aviso:
        texto = f"{aviso}\n\n{texto}"
    filas = []
    for it in items:
        etiqueta = it["nombre"]
        if tipo.con_precio and it.get("precio"):
            etiqueta += f" · {precio_txt(it['precio'])}"
        filas.append([btn(etiqueta, f"cat:v:{t}:{it['id']}")])
    filas.append([btn(f"➕ Agregar {tipo.singular}", f"cat:n:{t}")])
    filas.append([btn("🔙 Catálogo", "cat"), BTN_INICIO])
    await mostrar(update, texto, teclado(*filas))


async def pantalla_item(update: Update, t: str, id_: int, aviso: str = "") -> None:
    tipo = TIPOS[t]
    item = CATALOGOS[t].obtener(id_)
    if item is None:
        await pantalla_lista(update, t, "Ese ítem ya no existe.")
        return
    filas = [[btn("✏️ Nombre", f"cat:e:{t}:{id_}:nombre")]]
    if tipo.con_descripcion:
        filas.append([btn("✏️ Descripción", f"cat:e:{t}:{id_}:descripcion")])
    if tipo.con_precio:
        filas.append([btn("💲 Precio", f"cat:e:{t}:{id_}:precio"),
                      btn("📅 Días sugeridos", f"cat:dias:{id_}")])
    filas.append([btn("🗑 Eliminar", f"cat:d:{t}:{id_}")])
    filas.append([btn(f"🔙 {tipo.plural}", f"cat:l:{t}"), BTN_INICIO])
    texto = describir(t, item)
    if aviso:
        texto = f"{aviso}\n\n{texto}"
    await mostrar(update, texto, teclado(*filas))


async def confirmar_borrado(update: Update, t: str, id_: int) -> None:
    item = CATALOGOS[t].obtener(id_)
    if item is None:
        await pantalla_lista(update, t)
        return
    await mostrar(update, f"¿Seguro que quieres eliminar «{item['nombre']}»?\n\n"
                          "Los menús que ya se generaron no cambian.",
                  teclado([btn("🗑 Sí, eliminar", f"cat:D:{t}:{id_}"),
                           btn("Cancelar", f"cat:v:{t}:{id_}")]))


async def borrar(update: Update, t: str, id_: int) -> None:
    item = CATALOGOS[t].obtener(id_)
    CATALOGOS[t].eliminar(id_)
    await pantalla_lista(update, t, f"🗑 «{item['nombre']}» eliminado." if item else "")


async def pantalla_dias(update: Update, id_: int, alternar: int | None) -> None:
    cat = CATALOGOS["esp"]
    item = cat.obtener(id_)
    if item is None:
        await pantalla_lista(update, "esp")
        return
    dias = set(item.get("dias") or [])
    if alternar is not None and 0 <= alternar <= 6:
        dias ^= {alternar}
        item = cat.actualizar(id_, dias=sorted(dias))
    botones = [btn(("✅ " if d in dias else "") + DIAS_CORTOS[d], f"cat:dias:{id_}:{d}") for d in range(7)]
    await mostrar(update,
                  f"📅 ¿Qué días se sugiere «{item['nombre']}» automáticamente?\n\n"
                  "Toca para marcar o desmarcar.",
                  teclado(botones[:4], botones[4:], [btn("✅ Listo", f"cat:v:esp:{id_}")]))


# --------------------------------------------------------------------------- #
# Crear
# --------------------------------------------------------------------------- #

async def iniciar_nuevo(update: Update, context: Ctx, t: str) -> None:
    await pedir_texto(update, context, "cat_nombre",
                      f"✍️ Escribe el nombre del nuevo {TIPOS[t].singular}:",
                      {"t": t}, volver=f"cat:l:{t}")


@al_recibir_texto("cat_nombre")
async def recibir_nombre(update: Update, context: Ctx, texto: str, espera: dict) -> None:
    t = espera["t"]
    nombre = limpiar(texto)
    if not nombre:
        raise ErrorDatos("El nombre no puede estar vacío.")
    if CATALOGOS[t].buscar_por_nombre(nombre):
        raise ErrorDatos(f"Ya existe «{nombre}» en el catálogo.")
    if TIPOS[t].con_descripcion:
        await pedir_texto(update, context, "cat_desc",
                          f"Descripción de «{nombre}» (por ejemplo: res, cerdo y pechuga).\n"
                          "Si no lleva, toca Omitir.",
                          {"t": t, "nombre": nombre}, extra=[btn("⏭ Omitir", "txt:omitir")],
                          volver=f"cat:l:{t}")
        return
    await crear(update, context, t, nombre)


@al_recibir_texto("cat_desc")
async def recibir_descripcion(update: Update, context: Ctx, texto: str, espera: dict) -> None:
    t, nombre, desc = espera["t"], espera["nombre"], limpiar(texto)
    if TIPOS[t].con_precio:
        await pedir_texto(update, context, "cat_precio",
                          f"Precio de «{nombre}» (ej: 25000 o 25).\n"
                          "Si cambia seguido, toca Omitir y el bot lo pregunta cada vez.",
                          {"t": t, "nombre": nombre, "descripcion": desc},
                          extra=[btn("⏭ Omitir", "txt:omitir")], volver=f"cat:l:{t}")
        return
    await crear(update, context, t, nombre, descripcion=desc)


@al_recibir_texto("cat_precio")
async def recibir_precio(update: Update, context: Ctx, texto: str, espera: dict) -> None:
    precio = 0
    if texto:
        precio = parse_precio(texto)
        if precio is None:
            raise ErrorDatos("Precio inválido. Ejemplo: 25000")
    await crear(update, context, espera["t"], espera["nombre"],
                descripcion=espera["descripcion"], precio=precio, dias=[])


async def crear(update: Update, context: Ctx, t: str, nombre: str, **extra) -> None:
    item = CATALOGOS[t].crear(nombre, **extra)
    dejar_de_esperar(context)
    await pantalla_item(update, t, item["id"], f"✅ «{item['nombre']}» agregado.")


# --------------------------------------------------------------------------- #
# Editar
# --------------------------------------------------------------------------- #

CAMPOS = {"nombre": "el nuevo nombre", "descripcion": "la nueva descripción",
          "precio": "el nuevo precio (ej: 25000)"}


async def iniciar_edicion(update: Update, context: Ctx, t: str, id_: int, campo: str) -> None:
    item = CATALOGOS[t].obtener(id_)
    if item is None or campo not in CAMPOS:
        await pantalla_lista(update, t)
        return
    actual = item.get(campo) or "—"
    if campo == "precio":
        actual = precio_txt(item["precio"]) if item.get("precio") else "—"
    extra = [btn("🧹 Dejar vacío", "txt:omitir")] if campo != "nombre" else None
    await pedir_texto(update, context, "cat_editar",
                      f"«{item['nombre']}»\nActual: {actual}\n\nEscribe {CAMPOS[campo]}:",
                      {"t": t, "id": id_, "campo": campo}, extra=extra, volver=f"cat:v:{t}:{id_}")


@al_recibir_texto("cat_editar")
async def recibir_edicion(update: Update, context: Ctx, texto: str, espera: dict) -> None:
    t, id_, campo = espera["t"], espera["id"], espera["campo"]
    if campo == "precio":
        valor = 0
        if texto:
            valor = parse_precio(texto)
            if valor is None:
                raise ErrorDatos("Precio inválido. Ejemplo: 25000")
    else:
        valor = limpiar(texto)
    CATALOGOS[t].actualizar(id_, **{campo: valor})
    dejar_de_esperar(context)
    await pantalla_item(update, t, id_, "✅ Guardado.")
