"""Comprueba toques, turnos y marcador. Uso: python3 test.py (necesita playwright y Chrome)."""
import pathlib, sys
from playwright.sync_api import sync_playwright

shots = sys.argv[1] if len(sys.argv) > 1 else None
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    pg = b.new_page(viewport={"width": 390, "height": 780}, has_touch=True, is_mobile=True)
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.clock.install()
    pg.goto(pathlib.Path(__file__).with_name("index.html").as_uri())
    pg.wait_for_timeout(300)
    shot = lambda n, full=False: shots and pg.screenshot(path=f"{shots}/{n}.png", full_page=full)
    tap = lambda: pg.touchscreen.tap(200, 400)
    hits = lambda: pg.inner_text("#hits")
    def begin():                                                              # Empezar y dejar pasar la cuenta regresiva
        pg.click("#start"); pg.clock.run_for(5200)

    # sin palabras repetidas dentro de una categoría y sin huecos
    dup = pg.evaluate("""() => { const s = document.querySelector('body > script').textContent;
      return [...s.matchAll(/^  '([^']+)': '([^']+)'/gm)].map(m => { const w = m[2].split('|'); return [m[1], w.length, new Set(w).size, w.every(x => x.trim())]; }); }""")
    assert len(dup) == 12 and all(n == u == 40 and full for _, n, u, full in dup), dup

    shot("1-setup"); shot("1-setup-full", True)
    pg.click("#add"); assert pg.locator(".team").count() == 3
    pg.locator(".team input").nth(0).fill("Los <b>Primos</b>")
    pg.locator("#times input").nth(0).check()
    choose = lambda c: pg.click(f"#picks button:text-is('{c}')")
    pg.click("form .go"); assert pg.inner_text("#picker") == "Los <b>Primos</b>" and pg.locator("#picks button").count() == 12
    shot("2-pick"); choose("Películas"); assert pg.inner_text("#who") == "Los <b>Primos</b>" and "Películas" in pg.inner_text("#round")
    shot("2-ready")

    pg.click("#start"); assert pg.inner_text("#time") == "30" and pg.inner_text("#cat") == "Películas"
    assert pg.inner_text("#word") == "5"; tap(); pg.clock.run_for(2100)       # cuenta regresiva: los toques no cuentan
    assert pg.inner_text("#word") in "32" and pg.inner_text("#flash") == ""; shot("3-cuenta")
    pg.clock.run_for(3100); assert not pg.inner_text("#word").isdigit() and hits() == "0 bien" and int(pg.inner_text("#time")) >= 29
    tap(); assert hits() == "0 bien"; pg.clock.run_for(320); assert pg.inner_text("#flash") == "✓" and hits() == "1 bien"   # un toque = correcta
    tap(); pg.clock.run_for(600); assert hits() == "1 bien"                   # segundo toque lento: ignorado
    tap(); tap(); assert pg.inner_text("#flash") == "✗" and hits() == "1 bien"; pg.clock.run_for(500)                      # doble = mala
    shot("4-play")
    tap(); pg.clock.run_for(700); assert hits() == "2 bien"
    pg.keyboard.press("ArrowRight"); assert hits() == "3 bien"
    pg.clock.run_for(31000)
    assert pg.is_visible("#result") and pg.inner_text("#rsum") == "3 aciertos"
    assert pg.locator("#words button").count() == 5                           # 3 bien, 1 mala, la última
    pg.locator("#words button").last.click(); assert pg.inner_text("#rsum") == "4 aciertos"
    shot("5-result")
    assert pg.inner_text("#next") == "Turno de Equipo 2"

    pg.reload(); assert pg.inner_text("#who") == "Equipo 2"                   # recargar no pierde la partida
    assert pg.inner_text("#score li:first-child b") == "4"
    # todos juegan la misma categoría y después elige el siguiente equipo
    def turn():
        pg.click("#start"); assert pg.get_attribute("#flash", "class") == "big"; cat = pg.inner_text("#cat"); pg.clock.run_for(36000); return cat
    assert turn() == "Películas" and pg.inner_text("#next") == "Turno de Equipo 3"; pg.click("#next")
    assert turn() == "Películas" and pg.inner_text("#next") == "Equipo 2 elige categoría"; pg.click("#next")
    assert pg.inner_text("#picker") == "Equipo 2" and "Ronda 2" in pg.inner_text("#pround")
    # una partida guardada con palabras ya retiradas no las muestra
    pg.evaluate("() => { const s = JSON.parse(localStorage.charadas); s.decks.Animales = ['Palabra vieja']; localStorage.charadas = JSON.stringify(s); }")
    pg.reload(); assert pg.inner_text("#picker") == "Equipo 2"
    choose("Animales"); assert pg.inner_text("#who") == "Los <b>Primos</b>"
    begin(); assert pg.inner_text("#word") != "Palabra vieja"; pg.reload()
    assert turn() == "Animales"; pg.click("#next")

    finish = lambda: pg.click(".finish:visible")
    finish(); assert pg.inner_text("#win") == "Gana Los <b>Primos</b>"; shot("6-end")
    pg.click("#back"); assert pg.inner_text("#who") == "Equipo 2"; finish()
    pg.click("#again"); assert pg.is_visible("#pick")
    finish(); assert pg.inner_text("#win").startswith("Empate")
    pg.click("#edit"); assert pg.is_visible("#setup")

    # ninguna palabra se sale de la pantalla, en vertical ni en horizontal
    for w, h in ((320, 560), (780, 360)):
        pg.set_viewport_size({"width": w, "height": h})
        pg.click("form .go")
        for cat, n, *_ in dup:                                                # todas las palabras de todas las categorías
            choose(cat); seen = set()
            for _ in range(3):
                begin()
                for _ in range(14):
                    seen.add(pg.inner_text("#word"))
                    assert pg.evaluate("() => { const w = document.getElementById('word'), b = document.getElementById('box'); return w.scrollWidth <= b.clientWidth && w.offsetHeight <= b.clientHeight && document.documentElement.scrollWidth <= innerWidth; }"), pg.inner_text("#word")
                    pg.keyboard.press("ArrowRight"); pg.clock.run_for(310)
                seen.add(pg.inner_text("#word")); pg.clock.run_for(31000); pg.click("#next")
            assert len(seen) == n, (cat, len(seen))                           # 3 equipos, ninguna repetida antes de agotarla
        finish(); pg.click("#edit")

    # sonidos: cuenta (5), salida, acierto y fallo; y un toque justo antes del final cuenta
    pg.evaluate("""() => { window.notes = []; const s = OscillatorNode.prototype.start;
      OscillatorNode.prototype.start = function (t) { notes.push(this.frequency.value); s.call(this, t); }; }""")
    heard = lambda: [round(x) for x in pg.evaluate("notes.splice(0)")]
    pg.set_viewport_size({"width": 390, "height": 780})
    pg.click("form .go"); choose("Comida"); begin(); assert heard() == [600] * 5 + [523, 784]
    tap(); pg.clock.run_for(700); assert heard() == [880, 1319]
    tap(); tap(); pg.clock.run_for(700); assert heard() == [311, 208]
    while pg.evaluate("parseFloat(document.getElementById('level').style.transform.slice(7)) * 30000") > 250: pg.clock.run_for(50)
    tap(); pg.clock.run_for(400); assert pg.inner_text("#rsum") == "2 aciertos"
    pg.click("#next"); finish(); pg.click("#edit")

    # giro con el sensor cuando el móvil está bloqueado en vertical
    hold = lambda beta, gamma: (pg.evaluate("([beta, gamma]) => dispatchEvent(new DeviceOrientationEvent('deviceorientation', { beta, gamma }))", [beta, gamma]), pg.clock.run_for(700))
    state = lambda: pg.evaluate("""() => { const r = document.querySelector('main:not([hidden])').getBoundingClientRect(), b = document.body;
      return [b.classList.contains('turn') ? b.style.getPropertyValue('--r') : '', b.classList.contains('wide'), Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)]; }""")
    pg.set_viewport_size({"width": 390, "height": 780})
    hold(0, -90); assert state()[0] == ""                                     # la configuración no se gira
    pg.click("form .go"); choose("Transporte"); pg.clock.run_for(500)
    hold(90, 0); assert state()[:2] == ["", False]
    begin()                                 # la palabra sale en horizontal aunque el móvil esté en vertical
    assert state() == ["90deg", True, 0, 0, 390, 780]; shot("8-play-vertical")
    hold(0, 90); assert state()[0] == "-90deg"                                # y sigue el lado hacia el que se gira
    hold(90, 0); assert state()[0] == "-90deg"
    pg.clock.run_for(130000); assert state()[:2] == ["", False]               # los resultados vuelven a vertical
    pg.click("#next")
    hold(0, -90); assert state() == ["90deg", True, 0, 0, 390, 780]; shot("8-ready-girada")
    hold(0, 90); assert state()[0] == "-90deg"
    hold(5, 5); assert state()[0] == "-90deg"                                 # plano sobre la mesa: no cambia
    hold(-90, 0); assert state()[0] == "-90deg"                               # boca abajo: no cambia
    begin(); assert state() == ["-90deg", True, 0, 0, 390, 780]
    tap(); pg.clock.run_for(700); assert hits() == "1 bien"
    for _ in range(40):
        assert pg.evaluate("() => { const w = document.getElementById('word'), b = document.getElementById('box'); return w.scrollWidth <= b.clientWidth && w.offsetHeight <= b.clientHeight; }"), pg.inner_text("#word")
        pg.keyboard.press("ArrowRight"); pg.clock.run_for(310)
    # si el navegador sí gira, no se gira dos veces
    pg.set_viewport_size({"width": 780, "height": 390}); hold(0, -90)
    assert pg.evaluate("screen.orientation.angle") == 90 and state()[:2] == ["", True], state()
    pg.clock.run_for(130000); shot("9-result-horizontal")
    pg.click("#next"); shot("9-ready-horizontal"); finish(); shot("9-end-horizontal"); pg.click("#again"); shot("9-pick-horizontal"); finish(); pg.click("#edit"); shot("9-setup-horizontal")
    assert not errors, errors
    b.close()
print("OK")
