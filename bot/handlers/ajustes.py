"""Datos fijos del restaurante (pie del menú) e historial de menús."""

from telegram import Update

from menu import fecha_larga, parse_precio, precio_txt, resumen_texto
from storage import ETIQUETAS_AJUSTES, ErrorDatos, ajustes, historial, limpiar
from ui import (BTN_INICIO, Ctx, al_recibir_texto, btn, dejar_de_esperar, en_boton,
                mostrar, pedir_texto, teclado)


def _valor(clave: str, valor) -> str:
    if clave == "desechable":
        return precio_txt(valor) if valor else "no se muestra"
    return valor or "—"


@en_boton("aj")
async def boton_ajustes(update: Update, context: Ctx, args: list[str]) -> None:
    if len(args) >= 2 and args[0] == "e" and args[1] in ETIQUETAS_AJUSTES:
        clave = args[1]
        actual = _valor(clave, ajustes.todos()[clave])
        ejemplo = " (ej: 1500; vacío para no mostrarlo)" if clave == "desechable" else ""
        await pedir_texto(update, context, "ajuste",
                          f"{ETIQUETAS_AJUSTES[clave]}\nActual: {actual}\n\nEscribe el nuevo valor{ejemplo}:",
                          {"clave": clave}, volver="aj",
                          extra=[btn("🧹 Dejar vacío", "txt:omitir")] if clave == "desechable" else None)
        return
    await pantalla_ajustes(update)


async def pantalla_ajustes(update: Update, aviso: str = "") -> None:
    datos = ajustes.todos()
    lineas = ["⚙️ Datos del restaurante", "Salen en el encabezado y el pie del menú.", ""]
    lineas += [f"• {ETIQUETAS_AJUSTES[k]}: {_valor(k, datos[k])}" for k in ETIQUETAS_AJUSTES]
    if aviso:
        lineas.insert(0, aviso + "\n")
    filas = [[btn(f"✏️ {ETIQUETAS_AJUSTES[k]}", f"aj:e:{k}")] for k in ETIQUETAS_AJUSTES]
    filas.append([BTN_INICIO])
    await mostrar(update, "\n".join(lineas), teclado(*filas))


@al_recibir_texto("ajuste")
async def recibir_ajuste(update: Update, context: Ctx, texto: str, espera: dict) -> None:
    clave = espera["clave"]
    if clave == "desechable":
        valor = 0
        if texto:
            valor = parse_precio(texto)
            if valor is None:
                raise ErrorDatos("Valor inválido. Ejemplo: 1500")
    else:
        valor = limpiar(texto)
        if not valor:
            raise ErrorDatos("No puede quedar vacío.")
    ajustes.cambiar(clave, valor)
    dejar_de_esperar(context)
    await pantalla_ajustes(update, "✅ Guardado.")


@en_boton("his")
async def boton_historial(update: Update, context: Ctx, args: list[str]) -> None:
    if len(args) == 2 and args[0] == "v":
        menu = historial.obtener(args[1])
        if menu:
            await mostrar(update, resumen_texto(menu),
                          teclado([btn("📤 Enviar archivos", f"w:x:{args[1]}")],
                                  [btn("✏️ Corregir este menú", f"w:r:{args[1]}")],
                                  [btn("🔙 Historial", "his"), BTN_INICIO]))
            return
    fechas = historial.fechas(limite=15)
    texto = "🗂 Historial de menús\n\n" + ("Toca uno para verlo o reenviarlo." if fechas
                                          else "Todavía no se ha generado ningún menú.")
    filas = [[btn(fecha_larga(f), f"his:v:{f}")] for f in fechas]
    filas.append([BTN_INICIO])
    await mostrar(update, texto, teclado(*filas))
