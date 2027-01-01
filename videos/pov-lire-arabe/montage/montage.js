/* Montage POV Nuraq — tout est piloté par le temps.
 *
 * window.seek(t) dessine l'image à l'instant t (en secondes). Aucune animation CSS : chaque image se
 * calcule seule, donc plusieurs pages peuvent rendre la vidéo en parallèle.
 *
 * Données injectées par monte.mjs avant le chargement :
 *   SCENARIO  scenario.json          SOURCES  images de chaque plan
 *   PISTES    positions suivies      VOLUMES  volume des voix, image par image
 */
(() => {
  "use strict";
  const SC = window.SCENARIO;
  const PISTES = window.PISTES || {};
  const SRC = window.SOURCES || {};
  const VOL = window.VOLUMES || {};
  const G = window.GLYPHES;
  const W = 1080, H = 1920, FPS = SC.fps, FIN = SC.duree;
  const PLAN = Object.fromEntries(SC.plans.map((p) => [p.id, p]));
  const VOIX = Object.fromEntries(SC.voix.map((v) => [v.id, v]));

  // ------------------------------------------------------------------ outils
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const lerp = (a, b, k) => a + (b - a) * k;
  const ramp = (t, a, b) => (b <= a ? (t >= a ? 1 : 0) : clamp((t - a) / (b - a)));
  const smooth = (x) => x * x * (3 - 2 * x);
  const E = {
    out: (x) => 1 - Math.pow(1 - x, 3),
    in: (x) => x * x * x,
    io: (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2),
    out5: (x) => 1 - Math.pow(1 - x, 5),
  };
  /** Ressort amorti 0 → 1 (x en secondes). */
  const spring = (x, f = 1.9, d = 7.5) => (x <= 0 ? 0 : 1 - Math.exp(-d * x) * Math.cos(2 * Math.PI * f * x));
  const hasard = (n) => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };
  const scene = document.getElementById("scene");
  function h(tag, cls, parent, html) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (html != null) e.innerHTML = html;
    (parent || scene).appendChild(e);
    return e;
  }
  /** Espaces insécables de la ponctuation française : « Livre ! » ne se coupe jamais avant le signe. */
  const typo = (x) => x.replace(/ ([!?:;»])/g, "\u00a0$1").replace(/« /g, "«\u00a0");
  const css = (e, o) => Object.assign(e.style, o);
  const vis = (e, oui) => (e.style.display = oui ? "" : "none");
  const PICTOS = {
    ...window.FEATHER,
    mic: '<path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"></path><path d="M19 10v2a7 7 0 0 1-14 0v-2"></path><line x1="12" y1="19" x2="12" y2="23"></line><line x1="8" y1="23" x2="16" y2="23"></line>',
    square: '<rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect>',
    send: '<line x1="22" y1="2" x2="11" y2="13"></line><polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>',
    zap: '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon>',
  };
  const icone = (nom, taille, couleur, trait = 2, fond = "none") =>
    `<svg viewBox="0 0 24 24" width="${taille}" height="${taille}" fill="${fond}" stroke="${couleur}" stroke-width="${trait}" stroke-linecap="round" stroke-linejoin="round">${PICTOS[nom]}</svg>`;
  const rvb = (hexa) => [1, 3, 5].map((i) => parseInt(hexa.slice(i, i + 2), 16));
  const melange = (a, b, k) => { const x = rvb(a), y = rvb(b); return `rgb(${x.map((v, i) => Math.round(lerp(v, y[i], k))).join(",")})`; };
  /** Mot arabe tracé lettre par lettre ; rend le SVG et ses morceaux. */
  function motArabe(cle, parent, largeur, couleur = "#F7F5FA") {
    const g = G[cle];
    const box = h("div", "abs", parent);
    const ht = (largeur * g.boite[3]) / g.boite[2];
    css(box, { width: `${largeur}px`, height: `${ht}px` });
    box.innerHTML = `<svg viewBox="${g.boite.join(" ")}" width="${largeur}" height="${ht}">${g.parts.map((p) => `<path d="${p.d}" fill="${couleur}"></path>`).join("")}</svg>`;
    return { box, l: largeur, h: ht, parts: [...box.querySelectorAll("path")].map((e, i) => ({ e, ...g.parts[i] })) };
  }
  const volume = (id, t) => {
    const v = VOL[id];
    if (!v) return 0;
    const x = (t - VOIX[id].debut) * FPS, i = Math.floor(x);
    return x < 0 || i >= v.length - 1 ? 0 : lerp(v[i], v[i + 1], x - i);
  };
  const finVoix = (id) => VOIX[id].debut + (VOL[id] ? VOL[id].length / FPS : 1.5);

  // ------------------------------------------------------------------ images des plans
  const memo = new Map();
  function charge(src) {
    let p = memo.get(src);
    if (!p) {
      p = (async () => { const im = new Image(); im.src = src; await im.decode(); return im; })();
      memo.set(src, p);
      if (memo.size > 48) memo.delete(memo.keys().next().value);
    }
    return p;
  }
  const image = (id, i) => {
    const s = SRC[id];
    return s ? charge(`${s.base}f${String(clamp(i, 0, s.n - 1)).padStart(5, "0")}.${s.ext}`) : null;
  };
  const piste = (id, t, t0) => {
    const p = PISTES[id];
    if (!p) return {};
    return p[clamp(Math.round((t - t0) * FPS), 0, p.length - 1)] || {};
  };
  const px = (p) => (p ? [p[0] * W, p[1] * H] : [W / 2, H / 2]);

  // ------------------------------------------------------------------ calques (du fond vers l'avant)
  const fond = h("div", "calque"); fond.id = "fond";
  const lueurA = h("div", "lueur", fond), lueurB = h("div", "lueur", fond);
  const ui = h("div", "abs"); ui.id = "ui";
  const plan = h("canvas", "calque"); plan.width = W; plan.height = H;
  const pctx = plan.getContext("2d");
  const cine = h("div", "calque");
  const acteur = h("canvas", "calque"); acteur.width = W; acteur.height = H;
  const actx = acteur.getContext("2d");
  const fx = h("canvas", "calque"); fx.id = "fx"; fx.width = W; fx.height = H;
  const fctx = fx.getContext("2d");
  const vignette = h("div", "calque"); vignette.id = "vignette";
  const textes = h("div", "calque");
  const eclair = h("div", "calque");
  const grain = h("div", "calque"); grain.id = "grain";
  for (const c of [pctx, actx]) c.imageSmoothingQuality = "high";

  // ------------------------------------------------------------------ effets de lumière (calque « fx », mode écran)
  function halo(x, y, r, a, coul = "129,121,251") {
    if (a <= 0.003 || r <= 0) return;
    const g = fctx.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, `rgba(${coul},${a})`);
    g.addColorStop(0.35, `rgba(${coul},${a * 0.45})`);
    g.addColorStop(1, `rgba(${coul},0)`);
    fctx.fillStyle = g;
    fctx.fillRect(x - r, y - r, 2 * r, 2 * r);
  }
  function anneau(x, y, k, rmax, ep = 7, coul = "221,217,255", aplati = 1) {
    if (k <= 0 || k >= 1) return;
    fctx.save();
    fctx.translate(x, y); fctx.scale(1, aplati);
    fctx.beginPath(); fctx.arc(0, 0, rmax * E.out(k), 0, 7);
    fctx.strokeStyle = `rgba(${coul},${0.85 * (1 - k) ** 1.6})`; fctx.lineWidth = ep * (1 - 0.6 * k);
    fctx.stroke(); fctx.restore();
  }
  function etoile(x, y, r, a, rot = 0) {
    if (a <= 0.01 || r <= 0.4) return;
    fctx.save(); fctx.translate(x, y); fctx.rotate(rot);
    fctx.fillStyle = `rgba(238,234,255,${a})`; fctx.beginPath();
    for (let i = 0; i < 8; i++) {
      const q = i % 2 ? r * 0.30 : r, an = (i * Math.PI) / 4;
      fctx[i ? "lineTo" : "moveTo"](Math.cos(an) * q, Math.sin(an) * q);
    }
    fctx.closePath(); fctx.fill(); fctx.restore();
  }
  /** Petite gerbe d'étincelles. */
  function gerbe(x, y, t, t0, { n = 12, r = 240, duree = 0.7, taille = 15, graine = 1 } = {}) {
    const k = ramp(t, t0, t0 + duree);
    if (k <= 0 || k >= 1) return;
    for (let i = 0; i < n; i++) {
      const a = (i / n) * 6.283 + hasard(graine + i) * 0.7, d = r * (0.45 + 0.55 * hasard(graine * 3 + i)) * E.out(k);
      etoile(x + Math.cos(a) * d, y + Math.sin(a) * d + 60 * k * k, taille * (0.5 + 0.8 * hasard(graine * 7 + i)) * (1 - k), (1 - k) ** 0.7, a + k * 2);
    }
  }
  function fil(points, k, a = 1, ep = 7) {
    if (k <= 0 || a <= 0.01 || points.length < 2) return;
    const L = [0];
    for (let i = 1; i < points.length; i++) L.push(L[i - 1] + Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1]));
    const fin = L[L.length - 1] * clamp(k);
    const pts = [points[0]];
    for (let i = 1; i < points.length; i++) {
      if (L[i] <= fin) { pts.push(points[i]); continue; }
      const q = (fin - L[i - 1]) / (L[i] - L[i - 1]);
      pts.push([lerp(points[i - 1][0], points[i][0], q), lerp(points[i - 1][1], points[i][1], q)]);
      break;
    }
    fctx.lineCap = fctx.lineJoin = "round";
    for (const [w, c] of [[ep * 5, `rgba(97,87,248,${0.16 * a})`], [ep * 2.6, `rgba(129,121,251,${0.30 * a})`], [ep * 0.8, `rgba(238,234,255,${0.95 * a})`]]) {
      fctx.strokeStyle = c; fctx.lineWidth = w; fctx.beginPath();
      pts.forEach((p, i) => fctx[i ? "lineTo" : "moveTo"](p[0], p[1])); fctx.stroke();
    }
    const q = pts[pts.length - 1];
    halo(q[0], q[1], 60, 0.9 * a, "221,217,255");
  }

  // ------------------------------------------------------------------ textes
  const accroche = h("div", "accroche", textes, SC.textes.accroche.map((l, i) => `<div class="l${i + 1}">${typo(l)}</div>`).join(""));
  /** Sous-titres en pastilles. « | » : deux lignes, une pastille chacune. Sinon, la pastille s'allonge mot après mot. */
  const sousTitres = SC.voix.filter((v) => v.sous_titre).map((v) => {
    const box = h("div", `st ${v.qui}`, textes), lignes = typo(v.sous_titre).split(" | "), seule = lignes.length === 1;
    const bulles = lignes.map((l) => h("div", "bulle", box, seule ? "" : l));
    const mots = seule ? lignes[0].split(" ").map((m) => h("span", "", bulles[0], `${m} `)) : [];
    return { v, box, bulles, mots, cales: v.cales || [v.debut] };
  });
  const FIN_ST = { "moi-1-begaie": 6.0, "moi-2-soupir": 8.98, "masc-1-viens": 12.72, "masc-2-hop": 13.62, "moi-3-relit": 38.72 };
  function majSousTitres(t) {
    for (const s of sousTitres) {
      const a = s.cales[0] - 0.06, b = FIN_ST[s.v.id] ?? finVoix(s.v.id) + 0.35;
      const oui = t >= a && t < b;
      vis(s.box, oui);
      if (!oui) continue;
      const f = smooth(ramp(t, b - 0.12, b));
      css(s.box, { top: `${s.v.id === "masc-2-hop" ? 1372 : 1330}px`, opacity: 1 - f });
      s.bulles.forEach((e, i) => {
        const c = s.cales[i] - 0.06, k = spring(t - c, 2.1, 11);
        css(e, { opacity: ramp(t, c, c + 0.08), transform: `scale(${lerp(0.86, 1, k)})` });
      });
      if (s.mots.length > 1) {                          // le texte ne bouge pas : c'est la pastille qui s'ouvre
        const l = s.bulles[0].offsetWidth, marge = s.mots[0].offsetLeft;
        let w = 0;
        s.mots.forEach((m, i) => {
          const c = (s.cales[i] ?? a) - 0.06, d = i === s.mots.length - 1 ? l : m.offsetLeft + m.offsetWidth + marge * 0.58;
          m.style.opacity = ramp(t, c, c + 0.10);
          w = lerp(w, Math.min(l, d), i ? E.out(ramp(t, c, c + 0.16)) : 1);
        });
        s.bulles[0].style.clipPath = `inset(0 ${Math.max(0, l - w).toFixed(1)}px 0 0 round 34px)`;
      }
    }
  }
  const titres = SC.voix.filter((v) => v.titre).map((v) => {
    const box = h("div", "titre", textes);
    return { v, box, lignes: typo(v.titre).split(" | ").map((l) => h("div", "", box, l)), cales: v.cales || [v.debut] };
  });
  const FIN_TITRE = { "masc-3-lettres": 19.45, "masc-4-assemble": 22.45, "masc-5-lecons": 25.0, "masc-6-exercice": 28.45, "masc-7-voix-haute": 31.45, "masc-8-serie": 34.45 };
  function majTitres(t) {
    for (const s of titres) {
      const a = s.cales[0] - 0.05, b = FIN_TITRE[s.v.id];
      const oui = t >= a && t < b;
      vis(s.box, oui);
      if (!oui) continue;
      const f = E.in(ramp(t, b - 0.18, b));
      css(s.box, { opacity: 1 - f, transform: `translateY(${-26 * f}px)` });
      s.lignes.forEach((l, i) => {
        const c = (s.cales[i] ?? a) - 0.05, k = spring(t - c, 1.7, 10);
        css(l, { opacity: ramp(t, c, c + 0.12), transform: `translateY(${(1 - k) * 46}px)` });
      });
    }
  }

  // ------------------------------------------------------------------ interface du téléphone
  const UW = 540, UH = 1175, PAS = 700, CIBLE = 5;
  const filUi = h("div", "fil", ui);
  const IMAGES = [
    "radial-gradient(circle at 50% 78%, #FFD9A0 0 15%, rgba(255,217,160,0) 15.5%), radial-gradient(ellipse 90% 40% at 20% 104%, #7A4E8F 0 99%, rgba(0,0,0,0) 100%), radial-gradient(ellipse 90% 46% at 84% 108%, #5B3A78 0 99%, rgba(0,0,0,0) 100%), linear-gradient(180deg, #F29C7B, #E8748A)",
    "radial-gradient(circle at 50% 50%, #F6E7C8 0 15%, rgba(0,0,0,0) 15.4%), radial-gradient(circle at 50% 50%, #E07A5F 0 25%, rgba(0,0,0,0) 25.4%), radial-gradient(circle at 50% 50%, #F4F1EA 0 38%, rgba(0,0,0,0) 38.4%), linear-gradient(160deg, #3E8E8A, #2C6B70)",
    "radial-gradient(circle at 30% 34%, rgba(255,255,255,.85) 0 7%, rgba(0,0,0,0) 7.4%), radial-gradient(circle at 46% 30%, rgba(255,255,255,.85) 0 10%, rgba(0,0,0,0) 10.4%), radial-gradient(ellipse 120% 40% at 50% 104%, #4F9D69 0 99%, rgba(0,0,0,0) 100%), linear-gradient(180deg, #7CB8F2, #BFE0FA)",
    "radial-gradient(circle at 68% 30%, #FFE9A8 0 12%, rgba(0,0,0,0) 12.4%), linear-gradient(115deg, rgba(0,0,0,0) 48%, #2E2A4F 48.4%), linear-gradient(245deg, rgba(0,0,0,0) 56%, #3C3768 56.4%), linear-gradient(180deg, #5E5AA8, #B58BC9)",
    "radial-gradient(circle at 50% 46%, #F4F1EA 0 21%, rgba(0,0,0,0) 21.4%), radial-gradient(circle at 50% 46%, #3B3A4A 0 29%, rgba(0,0,0,0) 29.4%), linear-gradient(160deg, #E9B15B, #D98B4A)",
    "", "linear-gradient(160deg, #4B7FA8, #2E4E74)",
  ];
  const AVATARS = ["#E8917C", "#3BAFAD", "#F4C77E", "#8179FB", "#B58BC9", "#6157F8", "#5FA77B"];
  let carte, mot, interros = [];
  IMAGES.forEach((im, i) => {
    const p = h("div", "post", filUi);
    p.style.top = `${i * PAS}px`;
    const te = h("div", "tete", p, `<div class="av" style="background:${AVATARS[i]}"></div><div><div class="barre" style="width:${150 + 40 * hasard(i)}px"></div><div class="barre" style="width:${80 + 40 * hasard(i + 9)}px;margin-top:10px;opacity:.55"></div></div>`);
    const m = h("div", "media", p);
    m.style.background = im || "radial-gradient(circle at 50% 44%, #4A3E8C 0%, #2C2554 58%, #221D3D 100%)";
    h("div", "pied", p, `${icone("heart", 42, "#D9D4E2", 1.8)}${icone("message-circle", 42, "#D9D4E2", 1.8)}${icone("send", 40, "#D9D4E2", 1.8)}<div class="barre" style="width:130px;margin-left:8px"></div>`);
    if (i === CIBLE) {
      carte = m;
      mot = motArabe("mot", m, 372);
      css(mot.box, { left: `${(UW - mot.l) / 2}px`, top: `${(486 - mot.h) / 2 + 4}px` });
      [[40, 46, -16], [446, 36, 12], [60, 372, 9]].forEach(([x, y, r]) => interros.push({ e: h("div", "inter", m, "?"), x, y, r }));
      interros.forEach((q) => css(q.e, { left: `${q.x}px`, top: `${q.y}px`, fontSize: "96px" }));
    }
  });
  const monde = h("canvas", "abs", ui); monde.width = UW; monde.height = UH;
  const mctx = monde.getContext("2d");
  const uiHaut = h("div", "ui-haut", ui, `<span>21:30</span><span style="display:flex;gap:8px;align-items:center"><svg width="34" height="22" viewBox="0 0 34 22"><rect x="1" y="12" width="5" height="9" rx="1.5" fill="#F7F5FA"/><rect x="9" y="8" width="5" height="13" rx="1.5" fill="#F7F5FA"/><rect x="17" y="4" width="5" height="17" rx="1.5" fill="#F7F5FA"/><rect x="25" y="0" width="5" height="21" rx="1.5" fill="#F7F5FA"/></svg><svg width="44" height="22" viewBox="0 0 44 22"><rect x="1" y="1" width="36" height="20" rx="6" fill="none" stroke="#F7F5FA" stroke-width="2" opacity=".6"/><rect x="4.500" y="4.500" width="24" height="13" rx="3.500" fill="#F7F5FA"/></svg></span>`);
  const uiBas = h("div", "ui-bas", ui, ["home", "search", "heart", "user"].map((n, i) => icone(n, 42, i ? "#9F99AA" : "#F7F5FA", 2)).join(""));
  ui.insertBefore(monde, uiHaut);

  /** Transformation qui plaque l'interface sur les quatre coins de l'écran suivis dans l'image. */
  function plaque(e, w, ht, c) {
    const [[x0, y0], [x1, y1], [x2, y2], [x3, y3]] = c;
    const a1 = x1 - x2, a2 = x3 - x2, a3 = x0 - x1 + x2 - x3, b1 = y1 - y2, b2 = y3 - y2, b3 = y0 - y1 + y2 - y3;
    const d = a1 * b2 - a2 * b1, g = (a3 * b2 - a2 * b3) / d, k = (a1 * b3 - a3 * b1) / d;
    const m = [(x1 - x0 + g * x1) / w, (y1 - y0 + g * y1) / w, 0, g / w, (x3 - x0 + k * x3) / ht, (y3 - y0 + k * y3) / ht, 0, k / ht, 0, 0, 1, 0, x0, y0, 0, 1];
    e.style.transform = `matrix3d(${m.map((v) => +v.toFixed(8)).join(",")})`;
  }
  /** Le monde de Nuraq dans le téléphone : lueur violette, traits de vitesse, ondes. */
  function dessineMonde(t, { onde = -9, vitesse = 0, blanc = 0 }) {
    const c = mctx, x = UW / 2, y = UH / 2;
    c.globalCompositeOperation = "source-over";
    const g = c.createRadialGradient(x, y, 0, x, y, 720);
    g.addColorStop(0, melange("#9D86FF", "#EFEAFF", blanc)); g.addColorStop(0.22, melange("#6B52E6", "#DDD9FF", blanc));
    g.addColorStop(0.55, melange("#35267F", "#BBB7FD", blanc)); g.addColorStop(1, melange("#191233", "#8179FB", blanc));
    c.fillStyle = g; c.fillRect(0, 0, UW, UH);
    c.globalCompositeOperation = "lighter"; c.lineCap = "round";
    for (let i = 0; i < 70; i++) {
      const a = hasard(i) * 6.283, v = 0.35 + 0.9 * hasard(i + 50), u = (hasard(i + 99) + v * vitesse) % 1, d = 24 + 760 * u * u;
      const l = 10 + 120 * u * u;
      c.strokeStyle = `rgba(221,217,255,${0.55 * u * (1 - blanc)})`; c.lineWidth = 1 + 3.4 * u;
      c.beginPath(); c.moveTo(x + Math.cos(a) * d, y + Math.sin(a) * d); c.lineTo(x + Math.cos(a) * (d + l), y + Math.sin(a) * (d + l)); c.stroke();
    }
    for (let i = 0; i < 4; i++) {
      const k = clamp(onde - i * 0.16);
      if (k <= 0 || k >= 1) continue;
      c.strokeStyle = `rgba(238,234,255,${0.9 * (1 - k) ** 1.5})`; c.lineWidth = 9 * (1 - 0.7 * k);
      c.beginPath(); c.arc(x, y, 30 + 620 * E.out(k), 0, 7); c.stroke();
    }
  }
  /** Éclaire les lettres du mot : k(part) entre 0 et 1. */
  function eclaire(m, f, couleur = "#A79FFF") {
    for (const p of m.parts) {
      const k = clamp(f(p));
      p.e.setAttribute("fill", melange("#F7F5FA", couleur, k));
      p.e.style.filter = k > 0.04 ? `drop-shadow(0 0 ${26 * k}px rgba(150,135,255,${0.9 * k}))` : "none";
    }
  }

  function majTelephone(id, t, pos) {
    const coins = ["c0", "c1", "c2", "c3"].map((n) => px(pos[n]));
    plaque(ui, UW, UH, coins);
    const arrivee = CIBLE * PAS - 78;
    let y = arrivee, flou = 0, blanc = 0, km = 0;
    interros.forEach((q) => vis(q.e, false));
    css(carte, { transform: "none" });
    css(mot.box, { transform: "none" });
    if (id === "2a-mot") {
      const a = ramp(t, 3.0, 3.56);
      y = lerp(arrivee - 1560, arrivee, E.out5(a));
      flou = 15 * (1 - a) ** 3;
      // il essaie une lettre, hésite, recommence
      const c = VOIX["moi-1-begaie"].cales;
      const essai = (i, d) => Math.min(ramp(t, c[i], c[i] + 0.07), 1 - ramp(t, c[i] + d, c[i] + d + 0.22));
      eclaire(mot, (p) => Math.max(p.rang <= 1 ? essai(0, 0.34) : 0, p.rang === 0 ? essai(1, 0.42) : 0, p.rang <= 2 ? essai(2, 0.20) : 0));
      const tremble = Math.exp(-5 * Math.max(0, t - c[3])) * (t > c[3] ? 1 : 0);
      css(mot.box, { transform: `translateX(${Math.sin((t - c[3]) * 46) * 13 * tremble}px) scale(${1 + 0.05 * smooth(ramp(t, 3.5, 5.9))})` });
      interros.forEach((q, i) => {
        const t0 = c[i + 1] + [0.10, 0.16, 0.06][i], k = spring(t - t0, 2.2, 8);
        vis(q.e, t > t0);
        css(q.e, { transform: `rotate(${q.r + 4 * Math.sin(t * 2.4 + i)}deg) scale(${k})` });
      });
    } else if (id === "4b-plongeon") {
      eclaire(mot, () => 0);
      const im = 14.49;
      km = smooth(ramp(t, im, im + 0.26));
      blanc = E.in(ramp(t, 15.50, 16.0));
      const v = 0.5 * Math.pow(Math.max(0, t - im), 2.2);
      if (km > 0) dessineMonde(t, { onde: (t - im) / 0.95, vitesse: v, blanc });
      flou = 12 * km;
      css(carte, { transform: `scale(${1 + 0.35 * km})` });
    } else if (id === "6a-relit") {
      km = 1 - smooth(ramp(t, 36.16, 36.62));
      blanc = 1 - E.out(ramp(t, 36.0, 36.45));
      if (km > 0) dessineMonde(t, { vitesse: 0.4 + (36.6 - t) * 0.5, blanc });
      // cette fois les lettres s'allument d'un trait, de droite à gauche
      const d = [37.03, 37.15, 37.24, 37.36];
      const rang = { 0: 0, 2: 1, 4: 2, 5: 3 };
      eclaire(mot, (p) => ramp(t, d[rang[p.rang]], d[rang[p.rang]] + 0.10) * (1 - 0.35 * smooth(ramp(t, 37.9, 38.6))), "#BDB5FF");
      css(mot.box, { transform: `scale(${1 + 0.09 * smooth(ramp(t, 37.0, 37.5)) + 0.05 * Math.exp(-6 * Math.max(0, t - 37.77)) * (t > 37.77 ? 1 : 0)})` });
    }
    css(filUi, { transform: `translateY(${-y}px)`, filter: flou > 0.4 ? `blur(${flou.toFixed(1)}px)` : "none" });
    css(monde, { opacity: km });
    vis(monde, km > 0);
    css(uiHaut, { opacity: 1 - km }); css(uiBas, { opacity: 1 - km });
  }

  // ------------------------------------------------------------------ cinématique : lettres et mot (16 → 22,5)
  const noms = SC.mot.noms.map((n) => h("div", "nom", cine, n));
  const latin = h("div", "latin", cine, SC.mot.latin);
  const sens = h("div", "sens", cine, SC.mot.sens);
  const TEMPS = [17.5, 18.0, 18.5, 19.0], CLES = ["kaf", "ta", "alif", "ba"];
  function majLettres(t, pos) {
    noms.forEach((e, i) => {
      const a = TEMPS[i] - 0.02, b = TEMPS[i] + 0.47, oui = t >= a && t < b;
      vis(e, oui);
      if (!oui) return;
      const [x, y] = px(pos[`socle_${CLES[i]}`]), k = spring(t - a, 2.4, 11), f = ramp(t, b - 0.08, b);
      css(e, { left: `${x}px`, top: `${y + 92}px`, opacity: 1 - f, transform: `translate(-50%, 0) scale(${lerp(0.6, 1, k)})` });
    });
    const m = px(pos.mot);
    for (const [e, a, y] of [[latin, 21.08, 1304], [sens, 21.50, 1396]]) {
      const oui = t >= a && t < 22.5;
      vis(e, oui);
      if (!oui) continue;
      const k = spring(t - a, 1.9, 9), f = E.in(ramp(t, 22.3, 22.5));
      css(e, { top: `${y}px`, opacity: ramp(t, a, a + 0.08) * (1 - f), transform: `translateY(${-30 * f}px) scale(${lerp(0.7, 1, k)})` });
    }
    // lumières
    CLES.forEach((c, i) => {
      const [x, y] = px(pos[c]), [sx, sy] = px(pos[`socle_${c}`]);
      const a = t - TEMPS[i];
      if (a > 0 && a < 0.7) {
        halo(x, y, 430, 0.50 * Math.exp(-4.5 * a));
        anneau(sx, sy, a / 0.5, 380, 7, "187,183,253", 0.24);
        gerbe(x, y - 60, t, TEMPS[i], { n: 9, r: 300, graine: i + 3, taille: 17, duree: 0.55 });
      }
      const d = t - [16.42, 16.67, 16.92, 17.17][i];
      if (d > 0 && d < 0.5) anneau(sx, sy, d / 0.42, 170, 5, "187,183,253", 0.24);
    });
    // le fil de lumière relie les lettres, de droite à gauche
    const kf = E.io(ramp(t, 20.10, 20.74));
    if (kf > 0 && t < 21.05) fil(CLES.map((c) => px(pos[c])), kf, 1 - ramp(t, 20.86, 21.02), 8);
    const b = t - 21.0;
    if (b > 0 && b < 1.2) {
      halo(m[0], m[1], 900, 0.85 * Math.exp(-5 * b), "160,145,255");
      anneau(m[0], m[1], b / 0.75, 760, 12); anneau(m[0], m[1], (b - 0.10) / 0.8, 620, 6, "187,183,253");
      gerbe(m[0], m[1], t, 21.0, { n: 22, r: 620, duree: 0.95, taille: 26, graine: 21 });
    }
  }

  // ------------------------------------------------------------------ cinématique : cartes de l'app
  function porte(haut) { const e = h("div", "porte", cine); css(e, { top: `${haut}px` }); return e; }
  /** Entrée par le bas, sortie vers le haut, avec un peu de relief. */
  function glisse(e, t, a, b, { dy = 900, rx = 16 } = {}) {
    const oui = t >= a && t < b;
    vis(e, oui);
    if (!oui) return false;
    const k = spring(t - a, 1.25, 8.5), s = E.in(ramp(t, b - 0.26, b));
    const fl = Math.max(0, 1 - ramp(t, a, a + 0.24)) * 12 + s * 14;
    css(e, { opacity: Math.min(ramp(t, a, a + 0.10), 1 - s), transform: `perspective(2200px) translateY(${(1 - k) * dy - s * 620 + 5 * Math.sin(t * 1.7)}px) rotateX(${(1 - k) * rx - s * 16}deg) scale(${1 - 0.06 * s})`, filter: fl > 0.5 ? `blur(${fl.toFixed(1)}px)` : "none" });
    return true;
  }
  const P5 = (() => {   // parcours « Arabe coranique » (titres et descriptions de l'app)
    const e = porte(446), c = h("div", "carte", e);
    css(c, { height: "1010px" });
    const tete = h("div", "p-tete", c, `<img class="ile" src="../../promo-nuraq/spot/assets/img/island-quranic-arabic.webp"><div class="p-nom">Arabe coranique</div><div class="p-desc">De la lettre à l’analyse guidée d’un court passage.</div>`);
    const N = ["Lettres et sens de lecture", "Voyelles et signes", "Assembler et reconnaître un mot", "Mots coraniques fréquents"];
    const box = h("div", "abs", c); css(box, { left: "44px", top: "322px", width: "790px" });
    const rangs = N.map((n, i) => {
      const r = h("div", "p-rang", box); r.style.top = `${i * 168}px`;
      const tr = i < N.length - 1 ? h("div", "p-trait", r) : null;
      if (tr) css(tr, { top: "122px", height: "52px", background: "rgba(247,245,250,.14)", overflow: "hidden" });
      const pl = tr ? h("i", "", tr) : null;
      if (pl) css(pl, { display: "block", width: "100%", background: "#8179FB", borderRadius: "5px" });
      const no = h("div", "p-noeud", r, `<span>${i + 1}</span>`);
      const ch = h("div", "abs", no, icone("check", 62, "#F7F5FA", 3));
      h("div", "p-txt", r, `<b>${n}</b>`);
      return { r, no, num: no.querySelector("span"), ch, pl };
    });
    const T0 = 23.0;
    return (t) => {
      if (!glisse(e, t, 22.46, 25.04)) return;
      rangs.forEach((q, i) => {
        const a = T0 + 0.5 * i, k = spring(t - a, 2.3, 8), fait = t >= a, entre = spring(t - (22.56 + i * 0.07), 1.5, 9);
        css(q.r, { transform: `translateX(${(1 - entre) * 260}px)`, opacity: clamp(entre * 1.3) });
        css(q.no, { background: fait ? "linear-gradient(145deg, #8179FB, #5448E6)" : "rgba(247,245,250,.09)", color: fait ? "#F7F5FA" : "#9F99AA", transform: `scale(${fait ? lerp(0.72, 1, k) : 1})` });
        css(q.num, { opacity: fait ? 0 : 1 });
        css(q.ch, { opacity: fait ? 1 : 0, transform: `scale(${fait ? k : 0})` });
        if (q.pl) q.pl.style.height = `${100 * E.io(ramp(t, a + 0.10, a + 0.42))}%`;
        if (fait && t - a < 0.6) {
          const x = 70 + 46 + 58, y = 446 + 46 + 322 + i * 168 + 20;
          halo(x, y, 210, 0.65 * Math.exp(-6 * (t - a))); anneau(x, y, (t - a) / 0.5, 170, 7);
        }
      });
    };
  })();

  const P6 = (() => {   // exercice de la leçon 2 (question, réponses et explication de l'app)
    const e = porte(440), c = h("div", "carte", e);
    css(c, { height: "1090px" });
    const pi = h("div", "piste", c, "<i></i>").firstChild;
    h("div", "question", c, `Quel signe distingue <span class="ar">بَ</span> de <span class="ar">بِ</span> ?`);
    const tu = h("div", "tuiles", c);
    const tuile = (cle, son, i) => {
      const q = h("div", "tuile", tu), ech = 0.204, m = motArabe(cle, q, G[cle].boite[2] * ech);
      css(m.box, { left: "30px", top: `${236 + G[cle].boite[1] * ech}px` });      // même ligne d'écriture dans les deux tuiles
      const s = h("div", "son", q, son);
      return { q, m, s };
    };
    const T = [tuile("ba_fatha", "« ba »", 0), tuile("bi_kasra", "« bi »", 1)];
    const choix = ["Le sukun sur les deux.", "La fatha sur le premier et la kasra sous le second.", "Une shadda invisible sur le second."].map((x) => {
      const q = h("div", "choix", c, `<div class="rond"></div><div>${x}</div>`);
      return { q, r: q.querySelector(".rond") };
    });
    const coche = h("div", "abs", choix[1].r, icone("check", 32, "#10241A", 3.6));
    css(choix[1].r, { position: "relative" }); css(coche, { left: "5px", top: "5px" });
    const ex = h("div", "explication", c, `<b>${icone("check-circle", 46, "#55C98A", 2.4)}Bien vu !</b><p><span class="ar">بَ</span> se lit « ba », <span class="ar">بِ</span> se lit « bi ».</p>`);
    const TAP = 26.08, EXP = 26.62;
    return (t) => {
      if (!glisse(e, t, 24.96, 28.5)) return;
      const ok = smooth(ramp(t, TAP + 0.04, TAP + 0.18)), juste = smooth(ramp(t, 26.36, 26.5));
      pi.style.width = `${lerp(34, 58, E.io(ramp(t, 26.36, 26.8)))}%`;
      choix.forEach((q, i) => {
        const k = spring(t - (25.28 + i * 0.12), 1.6, 9.5);
        css(q.q, { opacity: clamp(k * 1.2) * (i === 1 ? 1 : 1 - 0.55 * juste), transform: `translateX(${(1 - k) * 320}px) scale(${i === 1 ? 1 - 0.035 * Math.sin(Math.PI * ramp(t, TAP - 0.02, TAP + 0.2)) : 1})` });
      });
      css(choix[1].q, { borderColor: juste > 0 ? melange("#8179FB", "#55C98A", juste) : ok > 0 ? "#8179FB" : "rgba(247,245,250,.10)", background: `rgba(${Math.round(lerp(lerp(31, 60, ok), 35, juste))},${Math.round(lerp(lerp(29, 52, ok), 62, juste))},${Math.round(lerp(lerp(39, 112, ok), 50, juste))},.96)` });
      css(choix[1].r, { background: juste > 0 ? melange("#6157F8", "#55C98A", juste) : ok > 0 ? "#6157F8" : "transparent", borderColor: ok > 0 ? "transparent" : "rgba(247,245,250,.18)" });
      css(coche, { opacity: juste, transform: `scale(${spring(t - 26.38, 2.4, 9)})` });
      const k = spring(t - EXP, 1.5, 9.5);
      vis(ex, t > EXP - 0.02);
      css(ex, { bottom: "24px", transform: `translateY(${(1 - k) * 330}px)`, opacity: clamp(k * 1.5) });
      // les deux signes s'allument l'un après l'autre, avec leur son
      T.forEach((q, i) => {
        const a = [26.86, 27.30][i], f = ramp(t, a, a + 0.12), pu = Math.exp(-4 * Math.max(0, t - a)) * (t > a ? 1 : 0);
        for (const p of q.m.parts) {
          p.e.setAttribute("fill", p.signe ? melange("#F7F5FA", "#A79FFF", f) : "#F7F5FA");
          p.e.style.filter = p.signe && f > 0 ? `drop-shadow(0 0 ${14 + 30 * pu}px rgba(150,135,255,.95))` : "none";
        }
        css(q.q, { borderColor: f > 0 ? `rgba(129,121,251,${0.35 + 0.5 * pu})` : "rgba(247,245,250,.10)" });
        css(q.s, { opacity: f, transform: `scale(${spring(t - a, 2.2, 9)})` });
      });
      // le doigt qui touche la réponse
      const d = ramp(t, TAP - 0.34, TAP), l = ramp(t, TAP + 0.10, TAP + 0.34);
      if (d > 0 && l < 1) { const x = lerp(960, 760, E.out(d)), y = lerp(1600, 1226, E.out(d)); halo(x, y, 74, 0.95 * Math.min(1, d * 2) * (1 - l), "247,245,250"); anneau(x, y, (t - TAP) / 0.45, 150, 7); }
    };
  })();

  const P7 = (() => {   // réponse à voix haute
    const e = porte(446), c = h("div", "carte", e);
    css(c, { height: "1000px" });
    const m = motArabe("mot", c, 470); css(m.box, { left: `${(876 - m.l) / 2}px`, top: "36px" });
    const bas = h("div", "abs", c); css(bas, { left: "44px", right: "44px", top: "540px" });
    const etat = h("div", "etat", bas), on = h("div", "ondes", bas), bt = h("div", "bouton", bas, `<span></span><em style="font-style:normal"></em>`);
    const barres = Array.from({ length: 27 }, () => h("i", "", on));
    const tr = h("div", "transcription", c, `<span>${icone("check-circle", 40, "#BBB7FD", 2.2)}Transcription</span><div class="ar" dir="rtl" style="font-size:120px;line-height:150px;text-align:center">${SC.mot.sans_signes}</div>`);
    const TAP = 29.28, STOP = 30.60;
    return (t) => {
      if (!glisse(e, t, 28.46, 31.54)) return;
      const ecoute = t >= TAP + 0.05 && t < STOP, apres = t >= STOP;
      etat.textContent = ecoute ? "Je t’écoute…" : apres ? "Réponse prête à valider" : "Appuie pour répondre";
      const v = volume("moi-4-micro", t);
      barres.forEach((b, i) => {
        const d = Math.abs(i - 13) / 13, a = ecoute ? 1 : 0, r = 0.5 + 0.5 * Math.sin(t * 19 + i * 1.9) * Math.sin(t * 7 + i * 0.8);
        css(b, { height: `${10 + a * (8 * r + 118 * v * (1 - 0.75 * d * d) * (0.35 + 0.65 * r))}px`, opacity: lerp(0.35, 1, a) });
      });
      const pu = ecoute ? 1 + 0.045 * (0.5 - 0.5 * Math.cos(((t - TAP) / 1.04) * 6.283)) : 1, ap = 1 - 0.06 * Math.sin(Math.PI * ramp(t, TAP - 0.02, TAP + 0.18));
      css(bt, { background: ecoute ? "#3A3450" : "#6157F8", border: ecoute ? "4px solid #8179FB" : "4px solid transparent", transform: `scale(${pu * ap})` });
      bt.firstChild.innerHTML = icone(ecoute ? "square" : "mic", 56, "#F7F5FA", 2.2);
      bt.lastChild.textContent = ecoute ? "Arrêter" : "Parler";
      // les lettres s'allument pendant qu'il les dit
      const rang = { 0: 0, 2: 1, 4: 2, 5: 3 };
      eclaire(m, (p) => { const a = 30.0 + 0.11 * rang[p.rang]; return ramp(t, a, a + 0.1) * (1 - 0.3 * smooth(ramp(t, 30.9, 31.3))); }, "#9C93FF");
      const k = spring(t - STOP - 0.04, 1.5, 9.5);
      vis(tr, t > STOP);
      css(tr, { bottom: "24px", transform: `translateY(${(1 - k) * 330}px)`, opacity: clamp(k * 1.5) });
      const d = ramp(t, TAP - 0.30, TAP), l = ramp(t, TAP + 0.10, TAP + 0.32), x = lerp(900, 590, E.out(d)), y = lerp(1640, 1290, E.out(d));
      if (d > 0 && l < 1) { halo(x, y, 74, 0.95 * Math.min(1, d * 2) * (1 - l), "247,245,250"); anneau(x, y, (t - TAP) / 0.45, 160, 7); }
      if (t > STOP + 0.1) gerbe(510, 1260, t, STOP + 0.12, { n: 14, r: 470, graine: 31, taille: 20 });
    };
  })();

  const P8 = (() => {   // série de jours
    const e = porte(446), c = h("div", "carte", e);
    css(c, { height: "836px" });
    const f = flamme(232);
    const ha = h("div", "s-haut", c, `<div class="s-f" style="position:relative;width:232px;height:232px">${f}</div><div><div class="s-num">0</div><div class="s-lib">jours de série</div></div>`);
    const fl = ha.querySelector(".s-f"), num = ha.querySelector(".s-num");
    h("div", "s-sep", c); h("div", "s-titre", c, "Tes 7 derniers jours");
    const jo = h("div", "s-jours", c), L = ["S", "D", "L", "M", "M", "J", "V"];
    const cel = L.map((l) => { const d = h("div", "s-jour", jo, `${l}<div class="s-rond"></div>`), r = d.querySelector(".s-rond"); return { r, k: h("div", "", r, icone("check", 54, "#F7F5FA", 3)) }; });
    const gains = h("div", "s-gains", c);
    const puces = [["zap", "+45 XP", 33.72], ["gemme", "+5 gemmes", 33.88]].map(([ic, x, a]) => ({ a, q: h("div", "puce", gains, `${ic === "gemme" ? gemme(50) : icone(ic, 46, "#FFD98A", 2, "#FFD98A")}<span>${x}</span>`) }));
    const T0 = 32.0;
    return (t) => {
      if (!glisse(e, t, 31.46, 34.52)) return;
      puces.forEach((p) => { const k = spring(t - p.a, 2.0, 8); css(p.q, { opacity: clamp(k * 1.6), transform: `scale(${t > p.a ? k : 0})` }); });
      let n = 0;
      cel.forEach((q, i) => {
        const a = T0 + 0.25 * i, fait = t >= a, k = spring(t - a, 2.3, 8.5);
        if (fait) n = i + 1;
        css(q.r, { background: fait ? "#6157F8" : "rgba(247,245,250,.08)", transform: `scale(${fait ? lerp(0.62, 1, k) : 1})` });
        css(q.k, { opacity: fait ? 1 : 0, transform: `scale(${fait ? k : 0})` });
        if (fait && t - a < 0.5) { const b = q.r.getBoundingClientRect(); halo(b.x + b.width / 2, b.y + b.height / 2, 150, 0.7 * Math.exp(-7 * (t - a))); }
      });
      num.textContent = String(n);
      const p = (t - T0) % 0.25, bat = t >= T0 && t < T0 + 1.75 ? Math.exp(-12 * p) : 0;
      css(num, { transform: `scale(${1 + 0.10 * bat})`, transformOrigin: "0 70%" });
      css(fl, { transform: `scale(${1 + 0.09 * bat + 0.02 * Math.sin(t * 5)}) rotate(${2.5 * Math.sin(t * 4)}deg)`, transformOrigin: "50% 80%" });
      if (t > 33.5) { halo(360, 640, 420, 0.42 * Math.exp(-3 * (t - 33.5)), "255,150,190"); gerbe(510, 660, t, 33.5, { n: 18, r: 560, graine: 41, taille: 24, duree: 0.9 }); }
    };
  })();
  /** Icône de série de l'app (app/components/ResourceIcon.tsx), version allumée simplifiée en dégradés. */
  function flamme(s) { return `<div style="position:absolute;inset:0">${window.ICONES_APP.flamme.replace(/width="\d+" height="\d+"/, `width="${s}" height="${s}"`)}</div>`; }
  function gemme(s) { return window.ICONES_APP.gemme.replace(/width="\d+" height="\d+"/, `width="${s}" height="${s}"`); }

  // ------------------------------------------------------------------ logo Nuraq (tracés officiels)
  const LG = window.NURAQ_LOGO;
  function trace(quoi, hauteur, parent, couleur = "#F7F5FA") {
    const [, , w, ht] = LG[quoi].viewBox.split(" ").map(Number), l = (hauteur * w) / ht;
    const b = h("div", "abs", parent, `<svg viewBox="${LG[quoi].viewBox}" width="${l}" height="${hauteur}"><path d="${LG[quoi].d}" fill="${couleur}" fill-rule="evenodd"></path></svg>`);
    return { b, l, h: hauteur };
  }
  const P9 = (() => {   // signature à la fin de la cinématique
    const e = h("div", "calque", cine), s = trace("mark", 410, e), n = trace("wordmark", 118, e);
    css(s.b, { left: `${W / 2 - s.l / 2}px`, top: "372px" }); css(n.b, { left: `${W / 2 - n.l / 2}px`, top: "852px" });
    return (t) => {
      const oui = t >= 34.46 && t < 36.0;
      vis(e, oui);
      if (!oui) return;
      const k = spring(t - 34.48, 1.5, 8), q = spring(t - 34.72, 1.6, 9), z = E.in(ramp(t, 35.42, 36.0));
      css(e, { transform: `scale(${1 + 1.7 * z})`, transformOrigin: "540px 600px", opacity: 1 - ramp(t, 35.8, 36.0) });
      css(s.b, { transform: `scale(${lerp(0.55, 1, k)})`, opacity: clamp(k * 1.5) });
      css(n.b, { transform: `translateY(${(1 - q) * 60}px)`, opacity: clamp(q * 1.4) });
      halo(540, 600, 720, 0.55 * clamp(k) + 0.5 * z);
      anneau(540, 600, (t - 34.5) / 0.8, 700, 10); gerbe(540, 600, t, 34.5, { n: 20, r: 620, graine: 51, taille: 26, duree: 1.0 });
    };
  })();

  // ------------------------------------------------------------------ mascotte posée sur les cartes (boucles 3D)
  const LOOP = { "m-saute": 15, "m-explique": 30, "m-ecoute": 30, "m-joie": 15, "m-salut": 30 };
  /** [boucle, début, fin, x du centre, bas, largeur, premier temps] */
  const JEU = [
    ["m-saute", 22.56, 25.04, 852, 1880, 430, 23.0],
    ["m-explique", 24.98, 28.50, 838, 1862, 430, 25.0],
    ["m-ecoute", 28.46, 30.74, 838, 1850, 440, 28.5],
    ["m-joie", 30.74, 31.54, 838, 1850, 440, 30.75],
    ["m-joie", 31.48, 34.52, 510, 1846, 500, 31.5],
    ["m-salut", 34.50, 36.0, 540, 1800, 620, 34.5],
  ];
  async function majActeur(t) {
    actx.clearRect(0, 0, W, H);
    for (const [id, a, b, x, bas, l, t0] of JEU) {
      if (t < a || t >= b || !SRC[id]) continue;
      const n = LOOP[id], i = (((Math.round((t - t0) * FPS) % n) + n) % n), im = await image(id, i);
      const reste = id === "m-joie" && a > 30.7 && a < 31;                   // même place que la pose précédente : pas d'entrée
      const k = reste ? 1 : spring(t - a, 1.5, 8), s = E.in(ramp(t, b - 0.20, b)) * (b > 30.7 && b < 30.8 ? 0 : 1);
      const ht = (l * im.height) / im.width, z = id === "m-salut" ? 1 + 1.9 * E.in(ramp(t, 35.42, 36.0)) : 1;
      const y = bas - ht + (1 - k) * 700 + s * (id === "m-salut" ? 0 : 500);
      actx.save();
      actx.globalAlpha = id === "m-salut" ? 1 - ramp(t, 35.8, 36.0) : 1;
      actx.translate(540, 600); actx.scale(z, z); actx.translate(-540, -600);
      actx.drawImage(im, x - l / 2, y, l, ht);
      actx.restore();
    }
  }

  // ------------------------------------------------------------------ appel à l'action
  const appel = h("div", "appel", textes);
  const am = trace("mark", 150, appel), an = trace("wordmark", 84, appel), pil = h("div", "pilule", appel, SC.textes.appel);
  css(am.b, { left: "0px", top: "0px" }); css(an.b, { left: `${am.l + 30}px`, top: "33px" });

  // ------------------------------------------------------------------ une image
  const planA = (t) => SC.plans.find((p) => t >= p.de - 1e-6 && t < p.a - 1e-6) || SC.plans[SC.plans.length - 1];
  const punch = (t, a, f = 0.03, d = 9) => (t >= a ? f * Math.exp(-d * (t - a)) : 0);

  window.seek = async (temps) => {
    const t = clamp(temps, 0, FIN - 1e-4), p = planA(t), motion = p.cadre === "motion";
    fctx.clearRect(0, 0, W, H); fctx.globalCompositeOperation = "lighter";
    // --- image 3D (ou vraies images) du plan
    const lettres = motion && t < 22.5, id = motion ? "5-lettres" : p.id;
    const t0 = motion ? 16.0 : p.de, pos = piste(id, t, t0);
    pctx.clearRect(0, 0, W, H);
    if (!motion || lettres) {
      const im = await image(id, Math.round((t - t0) * FPS));
      if (im) {
        const z = 1 + (motion ? 0 : punch(t, 10.34, 0.035) + punch(t, 13.90, 0.05, 11) + punch(t, 14.50, 0.045));
        const s = Math.max(W / im.width, H / im.height) * z, a = lettres ? 1 - E.in(ramp(t, 22.32, 22.5)) : 1, dy = lettres ? -260 * E.in(ramp(t, 22.3, 22.5)) : 0;
        pctx.globalAlpha = a; pctx.drawImage(im, (W - im.width * s) / 2, (H - im.height * s) / 2 + dy, im.width * s, im.height * s); pctx.globalAlpha = 1;
      }
    }
    // --- téléphone
    const tel = p.cadre === "B" && pos.c0;
    vis(ui, !!tel);
    if (tel) majTelephone(p.id, t, pos);
    // --- cinématique
    vis(fond, motion); vis(cine, motion); vis(vignette, true);
    css(vignette, { opacity: motion ? 0.55 : 0.8 });
    if (motion) {
      const r = 1 + 0.05 * Math.exp(-7 * ((t - 16) % 0.5));
      css(lueurA, { width: `${1500 * r}px`, height: `${1500 * r}px`, left: `${540 - 750 * r + 90 * Math.sin(t * 0.7)}px`, top: `${860 - 750 * r}px`, opacity: 0.85 });
      css(lueurB, { width: "1100px", height: "1100px", left: `${-420 + 120 * Math.sin(t * 0.5)}px`, top: "1180px", opacity: 0.55 });
      for (let i = 0; i < 34; i++) {                                       // poussières de lumière
        const y = (1 - ((hasard(i) + (t - 16) * (0.02 + 0.05 * hasard(i + 70))) % 1)) * H, x = hasard(i + 31) * W + 26 * Math.sin(t * 0.8 + i);
        fctx.fillStyle = `rgba(207,203,255,${0.10 + 0.34 * hasard(i + 12) * (0.6 + 0.4 * Math.sin(t * 2 + i * 1.7))})`;
        fctx.beginPath(); fctx.arc(x, y, 1.6 + 3 * hasard(i + 44), 0, 7); fctx.fill();
      }
      majLettres(t, lettres ? pos : {});
      if (!lettres) { noms.forEach((e) => vis(e, false)); vis(latin, false); vis(sens, false); }
      P5(t); P6(t); P7(t); P8(t); P9(t);
      await majActeur(t);
    } else actx.clearRect(0, 0, W, H);
    // --- lumières des plans 3D
    if (p.id === "3-apparition" && pos.dalle) {
      const [x, y] = px(pos.dalle), m = px(pos.masc), a = t - 10.34;
      if (a > 0 && a < 1.1) { halo(x, y, 760, 0.55 * Math.exp(-4.5 * a)); anneau(m[0], m[1], a / 0.6, 560, 10); gerbe(m[0], m[1], t, 10.34, { n: 18, r: 520, graine: 5, taille: 24, duree: 0.85 }); }
    }
    if (p.id === "4a-saut" && pos.masc) {
      // traînée lumineuse : la trajectoire suivie de la mascotte
      const q = PISTES["4a-saut"], i = Math.round((t - t0) * FPS), deb = Math.round((13.03 - t0) * FPS), arr = Math.min(i, Math.round((13.83 - t0) * FPS));
      const fin = 1 - ramp(t, 13.9, 14.1), tc = px(pos.tel);
      if (i > deb) {
        for (let j = Math.max(deb, arr - 13); j < arr; j++) {
          const k = 1 - (arr - j) / 13, a = px(q[j].masc), b = px(q[j + 1].masc), lg = lerp(46, 12, ramp(j, deb, deb + 24));
          fctx.lineCap = "round"; fctx.beginPath(); fctx.moveTo(...a); fctx.lineTo(...b);
          fctx.strokeStyle = `rgba(129,121,251,${0.34 * k * k * fin})`; fctx.lineWidth = lg * (0.5 + k); fctx.stroke();
          fctx.strokeStyle = `rgba(221,217,255,${0.55 * k * k * fin})`; fctx.lineWidth = lg * 0.30 * (0.3 + k); fctx.stroke();
        }
        for (let j = deb; j < arr; j += 2) {
          const age = (i - j) / FPS, k = age / 0.75, a = px(q[j].masc);
          if (k < 1) etoile(a[0] + 70 * (hasard(j) - 0.5), a[1] + 60 * (hasard(j + 5) - 0.5) + 90 * k * k, 20 * (1 - k), 0.9 * (1 - k), j + k * 2);
        }
      }
      const f = t - 13.86;
      if (f > 0) { halo(tc[0], tc[1], 620, 0.95 * Math.exp(-3.2 * f), "160,140,255"); anneau(tc[0], tc[1], f / 0.45, 430, 10); gerbe(tc[0], tc[1], t, 13.86, { n: 16, r: 420, graine: 9, taille: 22, duree: 0.6 }); }
    }
    if (p.id === "4b-plongeon" && tel) {
      const c = ["c0", "c1", "c2", "c3"].map((n) => px(pos[n])), x = c.reduce((s, q) => s + q[0], 0) / 4, y = c.reduce((s, q) => s + q[1], 0) / 4, a = t - 14.49;
      if (a > 0) { halo(x, y, 900, 0.70 * Math.exp(-3.4 * a), "160,140,255"); gerbe(x, y, t, 14.49, { n: 18, r: 560, graine: 15, taille: 24, duree: 0.8 }); }
    }
    if (p.id === "6a-relit" && tel) {
      const c = ["c0", "c1", "c2", "c3"].map((n) => px(pos[n])), a = t - 37.77;
      const x = (c[0][0] + c[1][0]) / 2, y = lerp((c[0][1] + c[1][1]) / 2, (c[2][1] + c[3][1]) / 2, 0.37);
      if (a > 0) { halo(x, y, 560, 0.45 * Math.exp(-3 * a)); gerbe(x, y, t, 37.77, { n: 18, r: 430, graine: 61, taille: 24, duree: 0.9 }); }
    }
    // --- textes
    const ka = E.in(ramp(t, 2.72, 2.96)), entre = 1 + 0.045 * Math.exp(-9 * t) * Math.cos(t * 16);
    vis(accroche, t < 2.97);
    css(accroche, { opacity: 1 - ka, transform: `translateY(${-50 * ka}px) scale(${entre})` });
    majSousTitres(t); majTitres(t);
    const ca = t >= 39.44 && t < 42.66;
    vis(appel, ca);
    if (ca) {
      const k = spring(t - 39.46, 1.7, 9), q = spring(t - 40.34, 1.9, 8), s = E.in(ramp(t, 42.36, 42.64));
      css(appel, { opacity: 1 - s, transform: `translateY(${-40 * s}px)` });
      for (const b of [am.b, an.b]) css(b, { opacity: clamp(k * 1.4), transform: `translateY(${(1 - k) * 50}px)` });
      css(pil, { opacity: clamp(q * 1.6), transform: `scale(${t > 40.34 ? lerp(0.5, 1, q) * (1 + 0.025 * Math.sin((t - 40.34) * 6.283) * ramp(t, 41, 41.3)) : 0})` });
      if (t > 40.34) gerbe(330, 492, t, 40.34, { n: 16, r: 460, graine: 71, taille: 22, duree: 0.8 });
    }
    // --- raccords lumineux : entrée et sortie du téléphone
    const fl = t < 16 ? 0.92 * E.in(ramp(t, 15.72, 16.0)) : t < 17 ? 0.92 * (1 - E.out(ramp(t, 16.0, 16.5))) : t < 36 ? 0.92 * E.in(ramp(t, 35.74, 36.0)) : t < 37 ? 0.92 * (1 - E.out(ramp(t, 36.0, 36.42))) : 0;
    css(eclair, { background: "radial-gradient(circle at 50% 46%, #F1EEFF 0%, #CFC9FF 45%, #8F84FB 100%)", opacity: fl });
    vis(eclair, fl > 0.002);
    css(grain, { backgroundPosition: `${Math.floor(hasard(Math.round(t * FPS)) * 256)}px ${Math.floor(hasard(Math.round(t * FPS) + 7) * 256)}px` });
  };

  window.DUREE = FIN;
  window.PRET = (async () => {
    await Promise.all([400, 500, 600, 700, 800].map((w) => document.fonts.load(`${w} 40px Poppins`, "Aé")));
    await document.fonts.load("700 40px Amiri", "كتاب");
    await Promise.all([...document.images].map((i) => i.decode().catch(() => {})));
    await window.seek(0);
    return true;
  })();
})();
