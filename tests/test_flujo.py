"""Recorre los flujos completos del bot con botones y texto simulados."""

from config import hoy


def test_armar_menu_completo(sesion):
    from storage import historial

    s = sesion.tocar("inicio").tocar("w")
    s.tocar(s.boton("Hoy"))
    assert "Precios" in s.ultimo

    # Precios escritos a mano: 3 categorías
    s.tocar("w:ptxt").escribir("13 15 17")
    assert "MENÚ $13.000" in s.ultimo and "1 de 3" in s.ultimo

    # $13.000: gulash + un almuerzo nuevo creado en el momento
    s.tocar(s.boton("Carne asada"))
    s.tocar(s.boton("Almuerzo nuevo")).escribir("Pollo sudado")
    s.tocar("txt:omitir")
    assert "Elegidos: Carne asada, Pollo sudado" in s.ultimo

    # $15.000: churrasco; luego se mueve el gulash a este precio
    s.tocar(s.boton("Siguiente"))
    s.tocar(s.boton("Churrasco"))
    s.tocar(s.boton("Carne asada"))
    assert "Elegidos: Churrasco, Carne asada" in s.ultimo

    # $17.000: parrillada
    s.tocar(s.boton("Siguiente"))
    s.tocar(s.boton("Parrillada tres carnes"))
    s.tocar(s.boton("Siguiente"))
    assert "Especiales" in s.ultimo

    # Especial: pide precio (no tiene) y se escribe
    s.tocar(s.boton("Bandeja paisa")).escribir("25")
    assert "✅ Bandeja paisa · $25.000" in s.botones

    # Entradas y principios empiezan vacíos; acompañamientos vienen marcados
    s.tocar(s.boton("Siguiente"))
    assert "Entradas" in s.ultimo and "Elegidos" not in s.ultimo
    s.tocar(s.boton("Sopa de ajiaco"))
    s.tocar(s.boton("Siguiente"))
    assert "Principios" in s.ultimo
    s.tocar(s.boton("Lentejas"))
    s.tocar(s.boton("Siguiente"))
    assert "Elegidos: Arroz, Papa, Maduro, Ensalada" in s.ultimo
    s.tocar(s.boton("Maduro"))
    s.tocar(s.boton("Siguiente"))
    resumen = s.ultimo
    assert "MENÚ $13.000\n  • Pollo sudado" in resumen
    assert "Carne asada" in resumen.split("MENÚ $15.000")[1]
    assert "HOY Bandeja paisa — $25.000" in resumen
    assert "PRINCIPIOS\n  • Lentejas" in resumen
    assert "Arroz, Papa y Ensalada" in resumen

    s.tocar("w:gen")
    assert any(d.endswith(".pdf") for d in s.chat.documentos)
    assert any(d.endswith(".docx") for d in s.chat.documentos)
    assert s.chat.documentos[0].endswith(".jpg")  # la imagen va primero
    assert "Otra imagen" in str(s.botones)
    guardado = historial.obtener(hoy().isoformat())
    assert [sec["precio"] for sec in guardado["secciones"]] == [13000, 15000, 17000]
    assert "wiz" not in s.context.user_data

    # RN01: el mismo día ya tiene menú -> ofrece reenviar o corregir
    s.tocar("w").tocar(f"w:f:{hoy().isoformat()}")
    assert "Ya hay un menú" in s.ultimo
    s.tocar(s.boton("Corregir"))
    assert "Pollo sudado" in s.ultimo

    # Corregir: pasar a 4 precios conserva lo elegido en los que se mantienen
    s.tocar("w:ptxt").escribir("13000 15000 17000 21000")
    assert "1 de 4" in s.ultimo and "Pollo sudado" in s.ultimo


def test_siguiente_menu_propone_lo_de_ayer(sesion):
    from storage import historial
    historial.guardar({"fecha": "2000-01-01", "secciones": [{"precio": 12000, "platos": []}],
                       "especiales": [], "entradas": ["Arroz con leche"], "acompanamientos": ["Arroz"]})
    s = sesion.tocar("w")
    s.tocar(s.boton("Hoy"))
    s.tocar(s.boton("desde cero"))
    assert "✅ $12.000" in s.botones
    s.tocar("w:pok")
    s.tocar("w:l:aco")
    assert "Elegidos: Arroz" in s.ultimo


def test_texto_invalido_sigue_esperando(sesion):
    s = sesion.tocar("w")
    s.tocar(s.boton("Hoy")).tocar("w:ptxt").escribir("muchos")
    assert "No entendí" in s.ultimo
    s.escribir("20 22")
    assert "MENÚ $20.000" in s.ultimo


def test_catalogo_crud(sesion):
    s = sesion.tocar("cat").tocar("cat:l:esp")
    s.tocar(s.boton("Agregar")).escribir("Ajiaco").tocar("txt:omitir").escribir("22000")
    assert "Ajiaco" in s.ultimo and "$22.000" in s.ultimo
    s.tocar(s.boton("Días")).tocar(s.boton("Dom"))
    assert "✅ Dom" in s.botones
    s.tocar(s.boton("Listo"))
    assert "Domingo" in s.ultimo
    s.tocar(s.boton("Eliminar")).tocar(s.boton("Sí, eliminar"))
    assert "eliminado" in s.ultimo

    # duplicado rechazado
    s.tocar("cat:l:ent").tocar("cat:n:ent").escribir("sopa de AJIACO")
    assert "Ya existe" in s.ultimo


def test_ajustes(sesion):
    s = sesion.tocar("aj").tocar("aj:e:direccion").escribir("Calle 1 # 2-3")
    assert "Dirección: Calle 1 # 2-3" in s.ultimo
    s.tocar("aj:e:desechable").escribir("2000")
    assert "$2.000" in s.ultimo


def test_cancelar_texto_vuelve(sesion):
    s = sesion.tocar("cat:l:alm").tocar("cat:n:alm")
    assert "espera" in s.context.user_data
    s.tocar("txt:cancelar")
    assert "espera" not in s.context.user_data and "Almuerzos" in s.ultimo


def test_copiar_menu_anterior(sesion):
    from datetime import date, timedelta
    from storage import historial
    h = hoy()
    # último sábado y último lunes antes de hoy
    sabado = h - timedelta(days=(h.weekday() - 5) % 7 or 7)
    lunes = h - timedelta(days=(h.weekday() - 0) % 7 or 7)
    historial.guardar({"fecha": sabado.isoformat(),
                       "secciones": [{"precio": 27000, "platos": [{"nombre": "Churrasco", "descripcion": ""}]}],
                       "especiales": [{"nombre": "Parrillada Glotón", "descripcion": "", "precio": 27000}],
                       "entradas": ["Sopa de pasta"], "principios": [], "acompanamientos": ["Arroz", "Plátano"]})
    historial.guardar({"fecha": lunes.isoformat(),
                       "secciones": [{"precio": 14000, "platos": [{"nombre": "Carne asada", "descripcion": ""}]}],
                       "especiales": [], "entradas": ["Crema de apio"], "principios": ["Lentejas"],
                       "acompanamientos": ["Arroz"]})
    s = sesion.tocar("w").tocar(f"w:f:{h.isoformat()}")
    assert "partir de un menú anterior" in s.ultimo
    finde = h.weekday() >= 5
    s.tocar(s.boton("fin de semana" if finde else "entre semana"))
    menu = s.context.user_data["wiz"]["menu"]
    assert menu["entradas"] == [] and menu["principios"] == []
    if finde:
        assert menu["especiales"][0]["nombre"] == "Parrillada Glotón"
    else:
        assert menu["secciones"][0]["platos"][0]["nombre"] == "Carne asada"
    s.tocar(s.boton("Elegir entradas"))
    assert "Entradas" in s.ultimo
    assert date.fromisoformat(menu["fecha"]) == h


def test_subir_fondos_y_otra_imagen(sesion):
    import io
    from PIL import Image
    from documentos.imagen import listar_fondos

    def imagen(ancho, alto, color):
        b = io.BytesIO()
        Image.new("RGB", (ancho, alto), color).save(b, "PNG")
        return b.getvalue()

    s = sesion.tocar("fon")
    assert "Fondos de la imagen (0)" in s.ultimo
    s.enviar_imagen(imagen(1024, 1536, "green"))
    s.enviar_imagen(imagen(1024, 1536, "blue"), como_archivo=False)
    assert "Fondos de la imagen (2)" in s.ultimo and "comprimida" in s.ultimo
    s.enviar_imagen(imagen(200, 300, "red"))
    assert "muy pequeña" in s.ultimo
    s.enviar_imagen(b"no soy una imagen")
    assert "no parece una imagen" in s.ultimo
    assert len(listar_fondos()) == 2

    # Fuera de la pantalla de fondos, una imagen no se guarda
    s.tocar("inicio").enviar_imagen(imagen(1024, 1536, "white"))
    assert "entra primero" in s.ultimo and len(listar_fondos()) == 2

    # Eliminar
    nombre = listar_fondos()[0].name
    s.tocar(f"fon:v:{nombre}").tocar(f"fon:D:{nombre}")
    assert len(listar_fondos()) == 1
    s.tocar("fon:D:../../config.py")  # no se sale de la carpeta
    assert len(listar_fondos()) == 1

    # Otra imagen de un menú guardado
    from storage import historial
    historial.guardar({"fecha": "2026-12-01", "secciones": [{"precio": 14000, "platos": [
        {"nombre": "Carne asada", "descripcion": ""}]}], "especiales": [], "entradas": [],
        "principios": [], "acompanamientos": ["Arroz"]})
    s.tocar("w:img:2026-12-01")
    assert s.chat.documentos[-1] == "menu 2026-12-01.jpg"
