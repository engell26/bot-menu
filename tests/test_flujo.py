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
    s.tocar(s.boton("Gulash de res"))
    s.tocar(s.boton("Almuerzo nuevo")).escribir("Pollo sudado")
    s.tocar("txt:omitir")
    assert "Elegidos: Gulash de res, Pollo sudado" in s.ultimo

    # $15.000: churrasco; luego se mueve el gulash a este precio
    s.tocar(s.boton("Siguiente"))
    s.tocar(s.boton("Churrasco"))
    s.tocar(s.boton("Gulash de res"))
    assert "Elegidos: Churrasco, Gulash de res" in s.ultimo

    # $17.000: parrillada
    s.tocar(s.boton("Siguiente"))
    s.tocar(s.boton("Parrillada tres carnes"))
    s.tocar(s.boton("Siguiente"))
    assert "Especiales" in s.ultimo

    # Especial: pide precio (no tiene) y se escribe
    s.tocar(s.boton("Bandeja paisa")).escribir("25")
    assert "✅ Bandeja paisa · $25.000" in s.botones

    # Entradas y acompañamientos: vienen todos marcados; se quita uno
    s.tocar(s.boton("Siguiente"))
    assert "Entradas" in s.ultimo
    s.tocar(s.boton("Siguiente"))
    s.tocar(s.boton("Pimentón"))
    s.tocar(s.boton("Siguiente"))
    resumen = s.ultimo
    assert "MENÚ $13.000\n  • Pollo sudado" in resumen
    assert "Gulash de res" in resumen.split("MENÚ $15.000")[1]
    assert "Bandeja paisa — $25.000" in resumen
    assert "Pimentón" not in resumen

    s.tocar("w:gen")
    assert any(d.endswith(".pdf") for d in s.chat.documentos)
    assert any(d.endswith(".docx") for d in s.chat.documentos)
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
    assert "$12.000" in s.ultimo or "$12.000" in str(s.botones)
    s.tocar("w:pok")
    s.tocar("w:l:ent")
    assert "Elegidos: Arroz con leche" in s.ultimo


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
    s.tocar("cat:l:ent").tocar("cat:n:ent").escribir("sancocho de PESCADO")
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
