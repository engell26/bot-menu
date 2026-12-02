"""
Asistente para armar el menú del día.

Pasos:  fecha → precios del día → almuerzos de cada precio → especiales
        → entradas → principios → acompañamientos → resumen → Word + PDF

Todo se elige con botones (tocar = marcar/desmarcar). El menú en proceso
vive en context.user_data["wiz"] y se guarda en disco con la persistencia del
bot, así que sobrevive a reinicios.
"""

import asyncio
import logging
from datetime import date, timedelta

from telegram import Update

from config import hoy
from documentos import generar_archivos, regenerar_imagen, rutas_menu
from menu import (DIAS, fecha_larga, menu_tiene_platos, menu_vacio, parse_lista_precios,
                  parse_precio, precio_txt, resumen_texto)
from storage import CATALOGOS, ErrorDatos, ajustes, historial, limpiar, normalizar
from ui import (BTN_INICIO, Ctx, al_recibir_texto, btn, dejar_de_esperar, en_boton,
                ir_a, mostrar, pedir_texto, teclado)

log = logging.getLogger(__name__)

PRECIOS_DEFAULT = [13000, 15000, 17000]
# Listas simples del menú: clave -> (emoji, título, campo del menú, texto del botón "nuevo")
NOMBRES_LISTA = {
    "ent": ("🥣", "Entradas", "entradas", "➕ Agregar otra"),
    "pri": ("🍝", "Principios", "principios", "➕ Agregar otro"),
    "aco": ("🍚", "Acompañamientos", "acompanamientos", "➕ Agregar otro"),
}
ORDEN_LISTAS = ["ent", "pri", "aco"]
# Primer menú (sin historial): acompañamientos de siempre.
ACOMPANAMIENTOS_DEFAULT = ["Arroz", "Papa", "Maduro", "Ensalada"]


# --------------------------------------------------------------------------- #
# Estado del asistente
# --------------------------------------------------------------------------- #

def _wiz(context: Ctx) -> dict | None:
    return context.user_data.get("wiz")


async def _menu_perdido(update: Update, context: Ctx) -> None:
    dejar_de_esperar(context)
    await mostrar(update, "El menú que estabas armando ya no está. Empecemos de nuevo.",
                  teclado([btn("📝 Armar menú", "w")], [BTN_INICIO]))


def texto_wizard(tipo: str):
    """Como @al_recibir_texto, pero verifica que haya un menú en proceso y lo pasa como 'wiz'."""
    def registrar(fn):
        async def envoltura(update: Update, context: Ctx, texto: str, espera: dict) -> None:
            wiz = _wiz(context)
            if wiz is None:
                await _menu_perdido(update, context)
                return
            await fn(update, context, wiz, texto, espera)
        al_recibir_texto(tipo)(envoltura)
        return fn
    return registrar


def _nuevo_wiz(context: Ctx, fecha: date, base: dict | None = None) -> dict:
    """
    Menú nuevo. Si hay 'base' (un menú anterior), se copian sus precios, almuerzos,
    especiales y acompañamientos; entradas y principios cambian a diario y empiezan vacíos.
    """
    menu = menu_vacio(fecha)
    if base:
        menu["secciones"] = [{"precio": s["precio"], "platos": [dict(p) for p in s["platos"]]}
                             for s in base.get("secciones", [])]
        menu["especiales"] = [dict(e) for e in base.get("especiales", [])]
        menu["acompanamientos"] = list(base.get("acompanamientos", []))
        wiz = {"menu": menu, "precios_sugeridos": [s["precio"] for s in menu["secciones"]] or PRECIOS_DEFAULT,
               "esp_sugeridos": True, "visto_resumen": False}
        context.user_data["wiz"] = wiz
        return wiz
    anterior = historial.ultimo(antes_de=menu["fecha"])
    # Entradas y principios cambian casi a diario: empiezan vacíos.
    # Los acompañamientos casi no cambian: se proponen los del último menú.
    if anterior:
        menu["acompanamientos"] = list(anterior.get("acompanamientos", []))
        precios = [s["precio"] for s in anterior.get("secciones", [])]
    else:
        menu["acompanamientos"] = list(ACOMPANAMIENTOS_DEFAULT)
        precios = []
    wiz = {"menu": menu, "precios_sugeridos": precios or PRECIOS_DEFAULT,
           "esp_sugeridos": False, "visto_resumen": False}
    context.user_data["wiz"] = wiz
    return wiz


def _quitar_de_secciones(menu: dict, nombre: str) -> None:
    clave = normalizar(nombre)
    for s in menu["secciones"]:
        s["platos"] = [p for p in s["platos"] if normalizar(p["nombre"]) != clave]


def _en_lista(lista: list[str], nombre: str) -> bool:
    return any(normalizar(x) == normalizar(nombre) for x in lista)


def _alternar_en_lista(lista: list[str], nombre: str) -> None:
    if _en_lista(lista, nombre):
        lista[:] = [x for x in lista if normalizar(x) != normalizar(nombre)]
    else:
        lista.append(nombre)


def _nav(wiz: dict, atras: str, siguiente: str) -> list:
    filas = [[btn("⬅️ Atrás", atras), btn("Siguiente ➡️", siguiente)]]
    if wiz["visto_resumen"]:
        filas.append([btn("📋 Ir al resumen", "w:res")])
    return filas


# --------------------------------------------------------------------------- #
# Enrutador de botones "w:..."
# --------------------------------------------------------------------------- #

@en_boton("w")
async def boton_wizard(update: Update, context: Ctx, args: list[str]) -> None:
    accion, resto = (args[0], args[1:]) if args else ("", [])

    # Acciones que no necesitan un menú en proceso
    if accion == "":
        await pantalla_fecha(update, context)
        return
    if accion in ("f", "x", "r"):
        try:
            fecha = date.fromisoformat(resto[0])
        except (IndexError, ValueError):
            await pantalla_fecha(update, context)
            return
        await {"f": elegir_fecha, "x": reenviar, "r": rehacer}[accion](update, context, fecha)
        return
    if accion == "b":  # w:b:<fecha>:<fecha base o 0>
        try:
            fecha = date.fromisoformat(resto[0])
            base = historial.obtener(resto[1]) if resto[1] != "0" else None
        except (IndexError, ValueError):
            await pantalla_fecha(update, context)
            return
        wiz = _nuevo_wiz(context, fecha, base)
        if base:
            await pantalla_resumen_base(update, wiz, resto[1])
        else:
            await pantalla_precios(update, context, wiz)
        return
    if accion == "img":  # w:img:<fecha> -> otra imagen con otro fondo
        await otra_imagen(update, resto[0] if resto else "")
        return
    if accion == "cancel":
        context.user_data.pop("wiz", None)
        await ir_a(update, context, "inicio")
        return

    wiz = _wiz(context)
    if wiz is None:
        await _menu_perdido(update, context)
        return

    try:
        n = [int(x) for x in resto if x.lstrip("-").isdigit()]
        t = resto[0] if resto and resto[0] in NOMBRES_LISTA else None
        match accion:
            case "p":
                await pantalla_precios(update, context, wiz)
            case "pok":
                aplicar_precios(wiz, wiz["precios_sugeridos"])
                await pantalla_seccion(update, wiz, 0)
            case "ptxt":
                await pedir_precios(update, context, wiz)
            case "s":
                await pantalla_seccion(update, wiz, n[0])
            case "st":
                alternar_almuerzo(wiz, n[0], n[1])
                await pantalla_seccion(update, wiz, n[0])
            case "sq":
                quitar_plato(wiz, n[0], n[1])
                await pantalla_seccion(update, wiz, n[0])
            case "sn":
                await pedir_texto(update, context, "wiz_alm_nombre",
                                  "✍️ Nombre del nuevo almuerzo:", {"i": n[0]}, volver=f"w:s:{n[0]}")
            case "e":
                await pantalla_especiales(update, wiz)
            case "et":
                await alternar_especial(update, context, wiz, n[0])
            case "ep":
                usar_precio_especial(wiz, n[0])
                dejar_de_esperar(context)
                await pantalla_especiales(update, wiz)
            case "en":
                await pedir_texto(update, context, "wiz_esp_nombre",
                                  "✍️ Nombre del especial:", volver="w:e")
            case "l" if t:
                await pantalla_lista(update, wiz, t)
            case "lt" if t:
                item = CATALOGOS[t].obtener(int(resto[1]))
                if item:
                    _alternar_en_lista(wiz["menu"][_campo(t)], item["nombre"])
                await pantalla_lista(update, wiz, t)
            case "lq" if t:
                lista = wiz["menu"][_campo(t)]
                i = int(resto[1])
                if 0 <= i < len(lista):
                    lista.pop(i)
                await pantalla_lista(update, wiz, t)
            case "ln" if t:
                await pedir_texto(update, context, "wiz_item_nombre",
                                  f"✍️ Escribe el nombre ({NOMBRES_LISTA[t][1].lower()}):",
                                  {"t": t}, volver=f"w:l:{t}")
            case "res":
                await pantalla_resumen(update, wiz)
            case "gen":
                await generar(update, context, wiz)
            case _:
                await pantalla_resumen(update, wiz)
    except (IndexError, ValueError):
        await pantalla_resumen(update, wiz)


def _campo(t: str) -> str:
    return NOMBRES_LISTA[t][2]


# --------------------------------------------------------------------------- #
# Paso 0: fecha (RN01: un menú por día)
# --------------------------------------------------------------------------- #

async def pantalla_fecha(update: Update, context: Ctx) -> None:
    h = hoy()
    m = h + timedelta(days=1)
    filas = [
        [btn(f"Hoy · {DIAS[h.weekday()]} {h.day}", f"w:f:{h.isoformat()}")],
        [btn(f"Mañana · {DIAS[m.weekday()]} {m.day}", f"w:f:{m.isoformat()}")],
    ]
    wiz = _wiz(context)
    if wiz:
        filas.insert(0, [btn(f"▶️ Continuar el de {fecha_larga(wiz['menu']['fecha'])}", "w:res"
                             if wiz["visto_resumen"] else "w:p")])
    filas.append([BTN_INICIO])
    await mostrar(update, "📝 Armar menú\n\n¿Para qué día es el menú?", teclado(*filas))


async def elegir_fecha(update: Update, context: Ctx, fecha: date) -> None:
    existente = historial.obtener(fecha.isoformat())
    if existente:
        await mostrar(update,
                      f"Ya hay un menú para el {fecha_larga(fecha.isoformat())} (solo se permite uno por día).\n\n"
                      "Puedes reenviar los archivos o corregirlo (el nuevo reemplaza al anterior).",
                      teclado([btn("📤 Reenviar archivos", f"w:x:{fecha.isoformat()}")],
                              [btn("✏️ Corregir ese menú", f"w:r:{fecha.isoformat()}")],
                              [btn("🔙 Volver", "w"), BTN_INICIO]))
        return
    # Ofrecer copiar el último menú de entre semana / fin de semana (los "combos" fijos).
    iso = fecha.isoformat()
    bases = []
    for finde in (fecha.weekday() >= 5, fecha.weekday() < 5):  # primero el del mismo tipo de día
        m = historial.ultimo(antes_de=iso, fin_de_semana=finde)
        if m and m["fecha"] not in [b["fecha"] for b in bases]:
            bases.append(m)
    if not bases:
        wiz = _nuevo_wiz(context, fecha)
        await pantalla_precios(update, context, wiz)
        return
    filas = []
    for m in bases:
        tipo = "fin de semana" if date.fromisoformat(m["fecha"]).weekday() >= 5 else "entre semana"
        filas.append([btn(f"📋 Copiar el de {fecha_larga(m['fecha']).rsplit(' de ', 1)[0]} ({tipo})",
                          f"w:b:{iso}:{m['fecha']}")])
    filas.append([btn("🆕 Empezar desde cero", f"w:b:{iso}:0")])
    filas.append([btn("🔙 Volver", "w"), BTN_INICIO])
    await mostrar(update,
                  f"📝 Menú del {fecha_larga(iso)}\n\n¿Quieres partir de un menú anterior? Se copian precios, "
                  "almuerzos, especiales y acompañamientos; las entradas y principios los eliges de nuevo.",
                  teclado(*filas))


async def pantalla_resumen_base(update: Update, wiz: dict, fecha_base: str) -> None:
    """Después de copiar: mostrar lo copiado e ir directo a lo que cambia cada día."""
    wiz["visto_resumen"] = True
    texto = (resumen_texto(wiz["menu"]) + f"\n\n📋 Copiado del {fecha_larga(fecha_base)}. "
             "Ahora elige las entradas y principios de hoy, o corrige lo que cambió.")
    await mostrar(update, texto, teclado(
        [btn("🥣 Elegir entradas ➡️", "w:l:ent")],
        [btn("💲 Precios", "w:p"), btn("🍽 Almuerzos", "w:s:0")],
        [btn("⭐ Especiales", "w:e"), btn("📋 Resumen", "w:res")],
        [btn("❌ Cancelar menú", "w:cancel")],
    ))


async def rehacer(update: Update, context: Ctx, fecha: date) -> None:
    existente = historial.obtener(fecha.isoformat())
    if not existente:
        await elegir_fecha(update, context, fecha)
        return
    menu = {**menu_vacio(fecha), **existente}
    context.user_data["wiz"] = {"menu": menu,
                                "precios_sugeridos": [s["precio"] for s in menu["secciones"]] or PRECIOS_DEFAULT,
                                "esp_sugeridos": True, "visto_resumen": True}
    await pantalla_resumen(update, context.user_data["wiz"])


async def reenviar(update: Update, context: Ctx, fecha: date) -> None:
    await enviar_archivos(update, fecha.isoformat())
    await mostrar(update, "📤 Listo, ahí están los archivos.", teclado_despues(fecha.isoformat()), nuevo=True)


# --------------------------------------------------------------------------- #
# Paso 1: precios del día
# --------------------------------------------------------------------------- #

async def pantalla_precios(update: Update, context: Ctx, wiz: dict) -> None:
    sugeridos = wiz["precios_sugeridos"]
    actuales = [s["precio"] for s in wiz["menu"]["secciones"]]
    texto = (f"💲 Precios · {fecha_larga(wiz['menu']['fecha'])}\n\n"
             "¿Qué precios de menú manejas este día?")
    if actuales:
        texto += "\n\nAhora: " + " · ".join(precio_txt(p) for p in actuales)
    filas = [
        [btn("✅ " + " · ".join(precio_txt(p) for p in sugeridos), "w:pok")],
        [btn("✏️ Escribir otros precios", "w:ptxt")],
        [btn("❌ Cancelar menú", "w:cancel")],
    ]
    await mostrar(update, texto, teclado(*filas))


async def pedir_precios(update: Update, context: Ctx, wiz: dict) -> None:
    await pedir_texto(update, context, "wiz_precios",
                      "✍️ Escribe los precios separados por espacio o coma.\n\n"
                      "Ejemplos:\n  13000 15000 17000\n  13 15 17 21   (se entiende en miles)",
                      volver="w:p")


@texto_wizard("wiz_precios")
async def recibir_precios(update: Update, context: Ctx, wiz: dict, texto: str, espera: dict) -> None:
    precios = parse_lista_precios(texto)
    if not precios:
        raise ErrorDatos("No entendí los precios. Ejemplo: 13000 15000 17000")
    if len(precios) > 8:
        raise ErrorDatos("Máximo 8 precios.")
    dejar_de_esperar(context)
    aplicar_precios(wiz, precios)
    wiz["precios_sugeridos"] = precios
    await pantalla_seccion(update, wiz, 0)


def aplicar_precios(wiz: dict, precios: list[int]) -> None:
    """Rehace las secciones conservando los almuerzos de los precios que se mantienen."""
    anteriores = {s["precio"]: s["platos"] for s in wiz["menu"]["secciones"]}
    wiz["menu"]["secciones"] = [{"precio": p, "platos": anteriores.get(p, [])} for p in sorted(precios)]


# --------------------------------------------------------------------------- #
# Paso 2: almuerzos de cada precio
# --------------------------------------------------------------------------- #

async def pantalla_seccion(update: Update, wiz: dict, i: int) -> None:
    secciones = wiz["menu"]["secciones"]
    if not secciones:
        await mostrar(update, "Primero define los precios del día.", teclado([btn("💲 Precios", "w:p")]))
        return
    i = max(0, min(i, len(secciones) - 1))
    sec = secciones[i]
    elegido_en = {normalizar(p["nombre"]): j for j, s in enumerate(secciones) for p in s["platos"]}

    texto = (f"🍽 MENÚ {precio_txt(sec['precio'])}  ({i + 1} de {len(secciones)})\n\n"
             "Toca los almuerzos que van en este precio.\n"
             "✅ = en este precio · 🔸 = ya está en otro precio (tócalo para pasarlo aquí)")
    if sec["platos"]:
        texto += "\n\nElegidos: " + ", ".join(p["nombre"] for p in sec["platos"])

    filas = []
    en_catalogo = set()
    for a in CATALOGOS["alm"].todos():
        clave = normalizar(a["nombre"])
        en_catalogo.add(clave)
        j = elegido_en.get(clave)
        if j == i:
            marca = "✅ "
        elif j is not None:
            marca = f"🔸 {precio_txt(secciones[j]['precio'])} · "
        else:
            marca = ""
        filas.append([btn(marca + a["nombre"], f"w:st:{i}:{a['id']}")])
    # Platos que no están en el catálogo (p. ej. de un menú viejo que se está corrigiendo)
    for k, p in enumerate(sec["platos"]):
        if normalizar(p["nombre"]) not in en_catalogo:
            filas.append([btn("✅ " + p["nombre"], f"w:sq:{i}:{k}")])

    filas.append([btn("➕ Almuerzo nuevo", f"w:sn:{i}")])
    atras = f"w:s:{i - 1}" if i > 0 else "w:p"
    siguiente = f"w:s:{i + 1}" if i < len(secciones) - 1 else "w:e"
    filas += _nav(wiz, atras, siguiente)
    await mostrar(update, texto, teclado(*filas))


def alternar_almuerzo(wiz: dict, i: int, id_alm: int) -> None:
    item = CATALOGOS["alm"].obtener(id_alm)
    secciones = wiz["menu"]["secciones"]
    if item is None or not (0 <= i < len(secciones)):
        return
    clave = normalizar(item["nombre"])
    ya_aqui = any(normalizar(p["nombre"]) == clave for p in secciones[i]["platos"])
    _quitar_de_secciones(wiz["menu"], item["nombre"])
    if not ya_aqui:
        secciones[i]["platos"].append({"nombre": item["nombre"], "descripcion": item.get("descripcion", "")})


def quitar_plato(wiz: dict, i: int, k: int) -> None:
    secciones = wiz["menu"]["secciones"]
    if 0 <= i < len(secciones) and 0 <= k < len(secciones[i]["platos"]):
        secciones[i]["platos"].pop(k)


@texto_wizard("wiz_alm_nombre")
async def recibir_alm_nombre(update: Update, context: Ctx, wiz: dict, texto: str, espera: dict) -> None:
    nombre = limpiar(texto)
    if not nombre:
        raise ErrorDatos("El nombre no puede estar vacío.")
    existente = CATALOGOS["alm"].buscar_por_nombre(nombre)
    if existente:
        # Ya estaba en el catálogo: simplemente se marca.
        dejar_de_esperar(context)
        _quitar_de_secciones(wiz["menu"], existente["nombre"])  # así queda marcado en este precio
        alternar_almuerzo(wiz, espera["i"], existente["id"])
        await pantalla_seccion(update, wiz, espera["i"])
        return
    await pedir_texto(update, context, "wiz_alm_desc",
                      f"Descripción de «{nombre}» (ej: res, cerdo y pechuga). Si no lleva, toca Omitir.",
                      {"i": espera["i"], "nombre": nombre},
                      extra=[btn("⏭ Omitir", "txt:omitir")], volver=f"w:s:{espera['i']}")


@texto_wizard("wiz_alm_desc")
async def recibir_alm_desc(update: Update, context: Ctx, wiz: dict, texto: str, espera: dict) -> None:
    item = CATALOGOS["alm"].crear(espera["nombre"], descripcion=limpiar(texto))
    dejar_de_esperar(context)
    alternar_almuerzo(wiz, espera["i"], item["id"])
    await pantalla_seccion(update, wiz, espera["i"])


# --------------------------------------------------------------------------- #
# Paso 3: especiales (cada uno con su precio)
# --------------------------------------------------------------------------- #

def _especial_elegido(wiz: dict, nombre: str) -> dict | None:
    return next((e for e in wiz["menu"]["especiales"] if normalizar(e["nombre"]) == normalizar(nombre)), None)


async def pantalla_especiales(update: Update, wiz: dict) -> None:
    menu = wiz["menu"]
    dia = date.fromisoformat(menu["fecha"]).weekday()
    catalogo = CATALOGOS["esp"].todos()

    texto = f"⭐ Especiales · {DIAS[dia]}\n\nToca los especiales que hay este día (cada uno lleva su precio)."
    if not wiz["esp_sugeridos"]:
        wiz["esp_sugeridos"] = True
        sugeridos = [e for e in catalogo if dia in (e.get("dias") or [])]
        if sugeridos:
            texto += ("\n\n💡 Los " + DIAS[dia].lower() + " suele haber: "
                      + ", ".join(e["nombre"] for e in sugeridos) + ". Tócalos para agregarlos.")

    filas = []
    en_catalogo = set()
    for e in catalogo:
        en_catalogo.add(normalizar(e["nombre"]))
        elegido = _especial_elegido(wiz, e["nombre"])
        if elegido:
            etiqueta = f"✅ {e['nombre']} · {precio_txt(elegido['precio'])}"
        else:
            sugerido = "💡 " if dia in (e.get("dias") or []) else ""
            etiqueta = sugerido + e["nombre"]
        filas.append([btn(etiqueta, f"w:et:{e['id']}")])
    for e in menu["especiales"]:
        if normalizar(e["nombre"]) not in en_catalogo:
            filas.append([btn(f"✅ {e['nombre']} · {precio_txt(e['precio'])}", "w:e")])

    filas.append([btn("➕ Especial nuevo", "w:en")])
    atras = f"w:s:{len(menu['secciones']) - 1}" if menu["secciones"] else "w:p"
    filas += _nav(wiz, atras, "w:l:ent")
    await mostrar(update, texto, teclado(*filas))


async def alternar_especial(update: Update, context: Ctx, wiz: dict, id_esp: int) -> None:
    item = CATALOGOS["esp"].obtener(id_esp)
    if item is None:
        await pantalla_especiales(update, wiz)
        return
    if _especial_elegido(wiz, item["nombre"]):
        wiz["menu"]["especiales"] = [e for e in wiz["menu"]["especiales"]
                                     if normalizar(e["nombre"]) != normalizar(item["nombre"])]
        await pantalla_especiales(update, wiz)
        return
    extra = [btn(f"✅ Usar {precio_txt(item['precio'])}", f"w:ep:{id_esp}")] if item.get("precio") else None
    await pedir_texto(update, context, "wiz_esp_precio",
                      f"💲 ¿Precio de «{item['nombre']}» para este día?\n\nEscríbelo (ej: 25000 o 25)"
                      + (" o usa el último." if extra else "."),
                      {"id": id_esp}, extra=extra, volver="w:e")


def usar_precio_especial(wiz: dict, id_esp: int, precio: int | None = None) -> None:
    item = CATALOGOS["esp"].obtener(id_esp)
    if item is None:
        return
    precio = precio or item.get("precio") or 0
    if not precio or _especial_elegido(wiz, item["nombre"]):
        return
    wiz["menu"]["especiales"].append({"nombre": item["nombre"], "descripcion": item.get("descripcion", ""),
                                      "precio": precio})


@texto_wizard("wiz_esp_precio")
async def recibir_esp_precio(update: Update, context: Ctx, wiz: dict, texto: str, espera: dict) -> None:
    precio = parse_precio(texto)
    if precio is None:
        raise ErrorDatos("Precio inválido. Ejemplo: 25000")
    CATALOGOS["esp"].actualizar(espera["id"], precio=precio)  # se recuerda como último precio
    dejar_de_esperar(context)
    usar_precio_especial(wiz, espera["id"], precio)
    await pantalla_especiales(update, wiz)


@texto_wizard("wiz_esp_nombre")
async def recibir_esp_nombre(update: Update, context: Ctx, wiz: dict, texto: str, espera: dict) -> None:
    nombre = limpiar(texto)
    if not nombre:
        raise ErrorDatos("El nombre no puede estar vacío.")
    existente = CATALOGOS["esp"].buscar_por_nombre(nombre)
    if existente:
        if _especial_elegido(wiz, existente["nombre"]):
            dejar_de_esperar(context)
            await pantalla_especiales(update, wiz)
        else:
            await alternar_especial(update, context, wiz, existente["id"])
        return
    await pedir_texto(update, context, "wiz_esp_desc",
                      f"Descripción de «{nombre}». Si no lleva, toca Omitir.",
                      {"nombre": nombre}, extra=[btn("⏭ Omitir", "txt:omitir")], volver="w:e")


@texto_wizard("wiz_esp_desc")
async def recibir_esp_desc(update: Update, context: Ctx, wiz: dict, texto: str, espera: dict) -> None:
    item = CATALOGOS["esp"].crear(espera["nombre"], descripcion=limpiar(texto), precio=0, dias=[])
    await pedir_texto(update, context, "wiz_esp_precio",
                      f"💲 ¿Precio de «{item['nombre']}»? (ej: 25000 o 25)", {"id": item["id"]}, volver="w:e")


# --------------------------------------------------------------------------- #
# Pasos 4, 5 y 6: entradas, principios y acompañamientos
# --------------------------------------------------------------------------- #

async def pantalla_lista(update: Update, wiz: dict, t: str) -> None:
    emoji, titulo, _, texto_nuevo = NOMBRES_LISTA[t]
    elegidos = wiz["menu"][_campo(t)]
    texto = f"{emoji} {titulo}\n\nToca para marcar o desmarcar."
    if elegidos:
        texto += "\n\nElegidos: " + ", ".join(elegidos)

    filas = []
    en_catalogo = set()
    for it in CATALOGOS[t].todos():
        en_catalogo.add(normalizar(it["nombre"]))
        marca = "✅ " if _en_lista(elegidos, it["nombre"]) else ""
        filas.append([btn(marca + it["nombre"], f"w:lt:{t}:{it['id']}")])
    for k, nombre in enumerate(elegidos):
        if normalizar(nombre) not in en_catalogo:
            filas.append([btn("✅ " + nombre, f"w:lq:{t}:{k}")])

    filas.append([btn(texto_nuevo, f"w:ln:{t}")])
    k = ORDEN_LISTAS.index(t)
    atras = f"w:l:{ORDEN_LISTAS[k - 1]}" if k > 0 else "w:e"
    siguiente = f"w:l:{ORDEN_LISTAS[k + 1]}" if k < len(ORDEN_LISTAS) - 1 else "w:res"
    filas += _nav(wiz, atras, siguiente)
    await mostrar(update, texto, teclado(*filas))


@texto_wizard("wiz_item_nombre")
async def recibir_item_nombre(update: Update, context: Ctx, wiz: dict, texto: str, espera: dict) -> None:
    t = espera["t"]
    nombre = limpiar(texto)
    if not nombre:
        raise ErrorDatos("El nombre no puede estar vacío.")
    item = CATALOGOS[t].buscar_por_nombre(nombre) or CATALOGOS[t].crear(nombre)
    dejar_de_esperar(context)
    lista = wiz["menu"][_campo(t)]
    if not _en_lista(lista, item["nombre"]):
        lista.append(item["nombre"])
    await pantalla_lista(update, wiz, t)


# --------------------------------------------------------------------------- #
# Paso 6: resumen y generación
# --------------------------------------------------------------------------- #

async def pantalla_resumen(update: Update, wiz: dict) -> None:
    wiz["visto_resumen"] = True
    menu = wiz["menu"]
    texto = resumen_texto(menu) + "\n\n¿Todo bien? Puedes corregir cualquier parte antes de generar."
    filas = [
        [btn("💲 Precios", "w:p"), btn("🍽 Almuerzos", "w:s:0")],
        [btn("⭐ Especiales", "w:e"), btn("🥣 Entradas", "w:l:ent")],
        [btn("🍝 Principios", "w:l:pri"), btn("🍚 Acompañamientos", "w:l:aco")],
        [btn("✅ Generar menú (imagen, PDF y Word)", "w:gen")],
        [btn("❌ Cancelar menú", "w:cancel")],
    ]
    await mostrar(update, texto, teclado(*filas))


async def generar(update: Update, context: Ctx, wiz: dict) -> None:
    menu = wiz["menu"]
    if not menu_tiene_platos(menu):
        await mostrar(update, "⚠️ El menú no tiene ningún almuerzo ni especial todavía.",
                      teclado([btn("🍽 Elegir almuerzos", "w:s:0")], [btn("📋 Resumen", "w:res")]))
        return
    await mostrar(update, "⏳ Generando el menú…")
    try:
        await asyncio.to_thread(generar_archivos, menu, ajustes.todos())
    except Exception:
        log.exception("Error generando los archivos del menú")
        await mostrar(update, "😕 No se pudieron generar los archivos. El menú sigue guardado aquí; "
                              "intenta de nuevo.", teclado([btn("🔁 Reintentar", "w:gen")],
                                                          [btn("📋 Resumen", "w:res")]), nuevo=True)
        return
    historial.guardar(menu)  # RN01: reemplaza el menú de ese día si ya existía
    context.user_data.pop("wiz", None)
    await enviar_archivos(update, menu["fecha"])
    await mostrar(update, f"✅ Menú del {fecha_larga(menu['fecha'])} listo.",
                  teclado_despues(menu["fecha"]), nuevo=True)


def teclado_despues(fecha: str):
    return teclado([btn("🔄 Otra imagen (otro fondo)", f"w:img:{fecha}")], [BTN_INICIO])


async def enviar_archivos(update: Update, fecha: str) -> None:
    docx, pdf, jpg = rutas_menu(fecha)
    if not docx.exists():
        menu = historial.obtener(fecha)
        if menu is None:
            await mostrar(update, "No encontré ese menú.", teclado([BTN_INICIO]), nuevo=True)
            return
        docx, pdf, jpg = await asyncio.to_thread(generar_archivos, menu, ajustes.todos())
    chat = update.effective_chat
    if jpg.exists():
        with open(jpg, "rb") as f:
            await chat.send_photo(f, caption=f"Menú · {fecha_larga(fecha)}")
    for ruta in (pdf, docx):
        if ruta.exists():
            with open(ruta, "rb") as f:
                await chat.send_document(f, filename=ruta.name)


async def otra_imagen(update: Update, fecha: str) -> None:
    menu = historial.obtener(fecha) if fecha else None
    if menu is None:
        await mostrar(update, "No encontré ese menú.", teclado([BTN_INICIO]), nuevo=True)
        return
    try:
        jpg = await asyncio.to_thread(regenerar_imagen, menu, ajustes.todos())
    except Exception:
        log.exception("Error generando otra imagen")
        await mostrar(update, "😕 No se pudo generar la imagen.", teclado([BTN_INICIO]), nuevo=True)
        return
    with open(jpg, "rb") as f:
        await update.effective_chat.send_photo(f, caption=f"Menú · {fecha_larga(fecha)}")
    await mostrar(update, "¿Te gusta esta?", teclado_despues(fecha), nuevo=True)
