// Web de Omnia: idioma (español/inglés, recordado), capturas en el idioma activo, pestañas de la galería y el fondo de
// puntos que se mueven y se enlazan, como el de Big Mode. Sin dependencias.
(() => {
  const root = document.documentElement;
  const text = {
    es: { title: "Omnia Game Suite", desc: "Omnia reúne tus juegos y ports de Linux en una biblioteca: Desktop para ratón y teclado, Big Mode para el mando." },
    en: { title: "Omnia Game Suite", desc: "Omnia brings your Linux games and ports into one library: Desktop for mouse and keyboard, Big Mode for controllers." },
  };
  function saved() { try { return localStorage.getItem("omnia-lang"); } catch (e) { return null; } }
  function setLang(lang, remember) {
    root.dataset.lang = lang;
    root.lang = lang;
    document.title = text[lang].title;
    document.querySelector('meta[name="description"]').setAttribute("content", text[lang].desc);
    document.querySelectorAll("img[data-shot]").forEach(img => {        // las capturas también cambian de idioma
      img.src = "img/" + img.dataset.shot + "-" + lang + ".webp";
      img.alt = img.closest("figure")?.querySelector(`figcaption [lang="${lang}"]`)?.textContent || "";
    });
    if (remember) { try { localStorage.setItem("omnia-lang", lang); } catch (e) {} }
  }
  const first = saved() || ((navigator.language || "es").toLowerCase().startsWith("es") ? "es" : "en");
  setLang(first, false);
  document.getElementById("lang").addEventListener("click", () => setLang(root.dataset.lang === "es" ? "en" : "es", true));

  // galería: Desktop / Big Mode
  document.querySelectorAll(".tabs button").forEach(btn => btn.addEventListener("click", () => {
    document.querySelectorAll(".tabs button").forEach(b => { b.classList.toggle("on", b === btn); b.setAttribute("aria-selected", b === btn); });
    document.querySelectorAll(".shots").forEach(p => { p.hidden = p.dataset.panel !== btn.dataset.tab; });
  }));

  // fondo: 64 puntos que se desplazan, dan la vuelta por los bordes y se enlazan cuando están cerca (como Constellation.qml)
  const canvas = document.getElementById("sky");
  const ctx = canvas.getContext("2d");
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const colors = ["54,98,163", "104,137,219", "126,194,214"];
  let w = 0, h = 0, dpr = 1;
  const pts = Array.from({ length: 64 }, () => ({ x: Math.random(), y: Math.random(), vx: (Math.random() - 0.5) * 0.012, vy: (Math.random() - 0.5) * 0.008, r: 0.6 + Math.random() * 1.3, p: Math.random() * 6.28 }));
  function resize() {
    dpr = Math.min(2, window.devicePixelRatio || 1);
    w = canvas.clientWidth; h = canvas.clientHeight;
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  let last = performance.now();
  function frame(now) {
    const dt = Math.min(0.1, (now - last) / 1000); last = now;
    ctx.clearRect(0, 0, w, h);
    const reach = Math.min(w, h) * 0.22;
    for (const q of pts) {
      q.x = (q.x + q.vx * dt + 1) % 1; q.y = (q.y + q.vy * dt + 1) % 1;
    }
    ctx.lineWidth = 1;
    for (let i = 0; i < pts.length; i++) for (let j = i + 1; j < pts.length; j++) {
      const dx = (pts[i].x - pts[j].x) * w, dy = (pts[i].y - pts[j].y) * h, d = Math.hypot(dx, dy);
      if (d < reach) {
        ctx.strokeStyle = `rgba(104,137,219,${(1 - d / reach) * 0.28})`;
        ctx.beginPath(); ctx.moveTo(pts[i].x * w, pts[i].y * h); ctx.lineTo(pts[j].x * w, pts[j].y * h); ctx.stroke();
      }
    }
    pts.forEach((q, i) => {
      const tw = 0.55 + 0.45 * Math.sin(now / 500 + q.p);
      ctx.fillStyle = `rgba(${colors[i % 3]},${0.55 * tw + 0.2})`;
      ctx.beginPath(); ctx.arc(q.x * w, q.y * h, q.r * 1.4, 0, 6.283); ctx.fill();
    });
    if (!still && !document.hidden) requestAnimationFrame(frame);
  }
  resize();
  window.addEventListener("resize", resize);
  document.addEventListener("visibilitychange", () => { if (!document.hidden && !still) { last = performance.now(); requestAnimationFrame(frame); } });
  requestAnimationFrame(frame);
})();
