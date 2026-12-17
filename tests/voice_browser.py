"""Optional browser smoke test against a local iChef server with a synthetic microphone."""
from playwright.sync_api import sync_playwright

with sync_playwright() as runtime:
    browser = runtime.chromium.launch(channel="msedge", headless=True,
        args=["--use-fake-device-for-media-stream", "--mute-audio"])
    page = browser.new_page(viewport={"width": 390, "height": 844})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.add_init_script("""
      navigator.mediaDevices.getUserMedia = async () => {
        const bus = new AudioContext();
        await bus.resume();
        const stream = bus.createMediaStreamDestination();
        window.device = stream.stream;
        window.feed = async text => {
          const r = await fetch("/voice/speak", {method:"POST",
            headers:{"Content-Type":"application/json"},body:JSON.stringify({text})});
          const node = bus.createBufferSource();
          node.buffer = await bus.decodeAudioData(await r.arrayBuffer());
          node.connect(stream);
          node.start();
        };
        return stream.stream;
      };
    """)
    page.goto("http://127.0.0.1:8015/voice/")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.locator("#orb img").evaluate("img => img.naturalWidth > 0")
    assert page.locator(".steam path").first.evaluate("p=>p.getAnimations().length === 1")
    page.emulate_media(reduced_motion="reduce", color_scheme="dark")
    page.wait_for_function("document.documentElement.dataset.theme === 'dark'")
    assert page.locator(".steam path").first.evaluate("p=>!p.getAnimations().length")
    palette = "getComputedStyle(document.documentElement).colorScheme"
    assert page.evaluate(palette) == "dark"
    page.locator("#open").click()
    page.locator('input[value="light"]').check()
    page.reload()
    assert page.evaluate(palette) == "light"
    page.emulate_media(reduced_motion="no-preference", color_scheme="light")
    page.locator("#open").click()
    page.locator('input[value="dark"]').check()
    assert page.evaluate(palette) == "dark"
    page.locator('input[value="system"]').check()
    assert page.evaluate(palette) == "light"
    page.locator("#shade").click(position={"x":350,"y":100})
    page.locator("#hands").check()
    page.wait_for_selector("#mic.recording")
    with page.expect_response("**/voice/listen"):
        page.evaluate("feed('What should I cook?')")
    page.wait_for_function("document.querySelector('#status').textContent.startsWith('Listening for')")
    assert not page.locator("article").count()
    page.evaluate("feed('Hey Chef, what should I cook?')")
    page.wait_for_selector("article.assistant", timeout=30000)
    assert "would you prefer" in page.locator("article.assistant").inner_text()
    page.wait_for_function("document.querySelector('#status').textContent.startsWith('Listening for')")
    # Simulate a long pause, then a follow-up crossing the PCM limit.
    page.route("**/voice/listen", lambda route: route.fulfill(json={"text":"more"}))
    page.route("**/chat", lambda route: route.fulfill(json={"content":"Done."}))
    page.evaluate("""() => {
        const now = Date.now;
        Date.now = () => now()+120000;
        const frame = new Float32Array(1024).fill(.1);
        listen(new Float32Array(1024));
        Date.now = now;
        for(let i=0; i<32*ctx.sampleRate/1024; i++) listen(frame);
        frame.fill(0);
        for(let i=0; !busy && i<2*ctx.sampleRate/1024; i++) listen(frame);
    }""")
    page.wait_for_function("document.querySelectorAll('article.assistant').length===2")
    assert page.locator("article.user").last.inner_text().endswith("more more")
    page.wait_for_function("!busy")
    page.locator("#sound").uncheck()
    page.locator("#text").fill("Check my pantry")
    page.locator("#text").press("Enter")
    page.wait_for_function("!busy && document.querySelectorAll('article.assistant').length===3")
    page.locator("#open").click()
    page.locator('[data-view="pantry"]').click()
    assert page.evaluate("device.getTracks().every(t=>t.readyState==='ended')")
    page.locator("#filter").fill("no-matching-food-123456")
    page.wait_for_selector("text=No matches. Try a different search.")
    page.set_viewport_size({"width": 1366, "height": 768})
    for view in ("history", "recipes", "chat"):
        page.locator(f'[data-view="{view}"]').click()
    page.wait_for_selector("#mic.recording")
    page.evaluate("""() => {
        const frame = new Float32Array(1024).fill(.1);
        for(let i=0; i<30; i++) listen(frame);
        finish();
    }""")
    page.wait_for_function("!busy && document.querySelectorAll('article.assistant').length===4")
    assert page.locator("article.user").last.inner_text().endswith("more")
    page.unroute("**/voice/listen")
    page.unroute("**/chat")
    page.route("**/voice/listen", lambda route: route.fulfill(json={"text":"Bye, Chef!"}))
    page.evaluate("""() => {
        const frame = new Float32Array(1024).fill(.1);
        for(let i=0; i<30; i++) listen(frame);
        finish();
    }""")
    page.wait_for_function("!hands.checked && !busy && !stream && !historyTurns.length")
    assert "Bye!" in page.locator("article.assistant").last.inner_text()
    page.unroute("**/voice/listen")
    assert page.evaluate("!conversationActive && device.getTracks().every(t=>t.readyState==='ended')")
    page.locator("#sound").uncheck()
    page.locator("#clear").click()
    page.locator("#orb").click()
    page.wait_for_selector("#mic.recording")
    page.evaluate("feed('What should I cook?')")
    page.wait_for_timeout(3000)
    page.locator("#mic").click()
    page.wait_for_function("document.querySelectorAll('article.assistant').length===1")
    page.locator("#clear").click()
    assert not page.locator("article").count()
    page.locator("[data-template]").click()
    assert page.locator("#text").input_value() == "I made "
    page.locator("#text").fill("What should I cook?")
    page.locator("#text").press("Enter")
    page.wait_for_selector("article.assistant")
    assert "would you prefer" in page.locator("article.assistant").inner_text()
    page.locator("#clear").click()
    page.evaluate("""() => {
        const post = window.fetch;
        window.fetch = async (...args) => {
            if(args[0]==='/chat') await new Promise(resolve=>setTimeout(resolve,850));
            return post(...args);
        };
    }""")
    page.locator("#text").fill("I made curry. What should I cook on the side?")
    page.locator("#text").press("Enter")
    page.wait_for_selector("#typing")
    page.wait_for_selector(".dish button")
    assert not page.locator("#typing").count()
    for trigger in page.locator(".dish button").all():
        trigger.click()
        assert trigger.get_attribute("aria-expanded") == "true"
        panel = page.locator("#" + trigger.get_attribute("aria-controls"))
        assert panel.locator("li").count() > 0
        trigger.click()
        assert trigger.get_attribute("aria-expanded") == "false"
    for i in range(1, 6):
        page.locator("#text").fill("Anything else?")
        page.locator("#text").press("Enter")
        followup = page.locator("article.assistant").nth(i).locator(".dish button").first
        followup.click()
        assert followup.get_attribute("aria-expanded") == "true"
    page.locator("#clear").click()
    def draft_response(route):
        messages = route.request.post_data_json["messages"]
        if len(messages) == 1:
            route.fulfill(json={"content":"Should I log toast?", "draft_id":"1234abcd"})
        else:
            assert messages[-2]["draft_id"] == "1234abcd"
            route.fulfill(json={"content":"Cancelled."})
    page.route("**/chat", draft_response)
    for request, reply in [("I made toast", "Should I log toast?"), ("cancel", "Cancelled.")]:
        page.locator("#text").fill(request)
        page.locator("#text").press("Enter")
        page.wait_for_selector("text=" + reply)
        assert "1234abcd" not in page.locator("#thread").inner_text()
    assert not errors, errors
    print("Passed hands-free wake, non-wake, track shutdown, tap mode and reset.")
    browser.close()
