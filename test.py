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

    # sin palabras repetidas dentro de una categoría y sin huecos
    dup = pg.evaluate("""() => { const s = document.querySelector('body > script').textContent;
      return [...s.matchAll(/^  '([^']+)': '([^']+)'/gm)].map(m => { const w = m[2].split('|'); return [m[1], w.length, new Set(w).size, w.every(x => x.trim())]; }); }""")
    assert len(dup) == 12 and all(n == u and full for _, n, u, full in dup), dup

    shot("1-setup"); shot("1-setup-full", True)
    pg.click("#add"); assert pg.locator(".team").count() == 3
    pg.locator(".team input").nth(0).fill("Los <b>Primos</b>")
    # sin categorías no empieza
    pg.eval_on_selector_all("#cats input:checked", "l => l.forEach(c => c.click())")
    pg.click("form .go"); assert pg.is_visible("#err") and pg.is_visible("#setup")
    pg.locator("#cats input").nth(6).check(); pg.locator("#times input").nth(0).check()
    pg.click("form .go"); assert pg.inner_text("#who") == "Los <b>Primos</b>"
    shot("2-ready")

    pg.click("#start"); assert pg.inner_text("#time") == "30"
    tap(); pg.clock.run_for(400); assert pg.inner_text("#flash") == ""       # toque de más tras Empezar
    pg.clock.run_for(300)
    tap(); tap(); assert hits() == "1 bien"; shot("3-flash"); pg.clock.run_for(500)   # doble = correcta
    tap(); assert pg.inner_text("#flash") == "✓"; pg.clock.run_for(320)      # uno = mala, tras el margen
    assert pg.inner_text("#flash") == "✗" and hits() == "1 bien"
    tap(); pg.clock.run_for(600)                                              # segundo toque lento: ignorado
    shot("4-play")
    tap(); tap(); pg.clock.run_for(500); assert hits() == "2 bien"
    pg.keyboard.press("ArrowRight"); assert hits() == "3 bien"
    pg.clock.run_for(31000)
    assert pg.is_visible("#result") and pg.inner_text("#rsum") == "3 aciertos"
    assert pg.locator("#words button").count() == 5                           # 3 bien, 1 mala, la última
    pg.locator("#words button").last.click(); assert pg.inner_text("#rsum") == "4 aciertos"
    shot("5-result")
    assert pg.inner_text("#next") == "Turno de Equipo 2"

    pg.reload(); assert pg.inner_text("#who") == "Equipo 2"                   # recargar no pierde la partida
    assert pg.inner_text("#score li:first-child b") == "4"
    pg.click("#finish"); assert pg.inner_text("#win") == "Gana Los <b>Primos</b>"; shot("6-end")
    pg.click("#again"); assert pg.inner_text("#score li:first-child b") == "0"
    pg.click("#finish"); assert pg.inner_text("#win").startswith("Empate")
    pg.click("#edit"); assert pg.is_visible("#setup")

    # ninguna palabra se sale de la pantalla, en vertical ni en horizontal
    pg.eval_on_selector_all("#cats input:not(:checked)", "l => l.forEach(c => c.click())")
    for w, h in ((320, 560), (780, 360)):
        pg.set_viewport_size({"width": w, "height": h})
        pg.click("form .go"); pg.click("#start"); pg.clock.run_for(600)
        for _ in range(60):
            assert pg.evaluate("() => { const w = document.getElementById('word'), b = document.getElementById('box'); return w.scrollWidth <= b.clientWidth && w.offsetHeight <= b.clientHeight && document.documentElement.scrollWidth <= innerWidth; }"), pg.inner_text("#word")
            pg.keyboard.press("ArrowRight"); pg.clock.run_for(310)
            if not pg.is_visible("#play"): break
        shot(f"7-play-{w}"); pg.clock.run_for(130000); pg.click("#next"); pg.click("#finish"); pg.click("#edit")
    assert not errors, errors
    b.close()
print("OK")
