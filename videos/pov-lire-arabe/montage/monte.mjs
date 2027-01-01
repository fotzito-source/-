#!/usr/bin/env node
/**
 * Assemble la vidéo POV : plans 3D (ou vraies images), textes, cinématique et son.
 *
 *   node monte.mjs                        # vidéo complète → ../nuraq-pov.mp4 et ../nuraq-pov-sans-choeur.mp4
 *   node monte.mjs --stills 1.5,10.4,21.2 # images de contrôle dans montage/cache/controle/
 *   node monte.mjs --de 9 --a 16          # un extrait → montage/cache/extrait.mp4
 *   node monte.mjs --son                  # remet seulement le son dans les deux vidéos (quelques secondes)
 *
 * Pour chaque plan, la source est cherchée dans cet ordre :
 *   1. ../plans/reel/<plan>.mp4|mov   vraies images (recadrées en 9:16, ramenées à 30 i/s)
 *   2. ../rendu/<plan>/               images que Blender vient de calculer (blender/rendre.py)
 *   3. ../plans/<plan>.mp4|webm       plan 3D déjà encodé, fourni dans le dépôt
 *
 * Variables : JOBS (pages en parallèle), PLAYWRIGHT_MODULE, PROVISOIRE (dossier d'images de secours).
 */
import { execFileSync, spawn } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, readdirSync, renameSync, rmSync, symlinkSync } from "node:fs";
import { dirname, join, extname } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { createRequire } from "node:module";
import os from "node:os";

const ICI = dirname(fileURLToPath(import.meta.url));
const PROJET = dirname(ICI);
const CACHE = join(ICI, "cache");
const require = createRequire(import.meta.url);
const pw = process.env.PLAYWRIGHT_MODULE || "/opt/node22/lib/node_modules/playwright";
const { chromium } = require(existsSync(pw) ? pw : "playwright");
const SC = JSON.parse(readFileSync(join(PROJET, "scenario.json"), "utf8"));
const FPS = SC.fps;
const args = process.argv.slice(2);
const opt = (n, d) => (args.includes(`--${n}`) ? args[args.indexOf(`--${n}`) + 1] : d);
const jobs = Number(process.env.JOBS || Math.max(1, Math.min(4, os.cpus().length)));

// ---------------------------------------------------------------- --son : l'image est déjà montée, on ne change que la bande-son
if (args.includes("--son")) {
  mkdirSync(CACHE, { recursive: true });
  for (const [wav, mp4] of [["mixage", "nuraq-pov"], ["mixage-sans-choeur", "nuraq-pov-sans-choeur"]]) {
    const neuf = join(CACHE, `${mp4}.mp4`);
    execFileSync("ffmpeg", ["-y", "-v", "error", "-i", join(PROJET, "nuraq-pov.mp4"), "-i", join(PROJET, "son", `${wav}.wav`), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", neuf]);
    renameSync(neuf, join(PROJET, `${mp4}.mp4`));
    console.log(`${mp4}.mp4 : son remplacé`);
  }
  process.exit(0);
}

// ---------------------------------------------------------------- sources d'images
const BOUCLES = { "m-saute": 15, "m-explique": 30, "m-ecoute": 30, "m-joie": 15, "m-salut": 30 };
const attendus = { ...Object.fromEntries(SC.plans.filter((p) => p.cadre !== "motion").map((p) => [p.id, Math.round((p.a - p.de) * FPS)])), "5-lettres": Math.round(6.5 * FPS), ...BOUCLES };
const images = (d) => (existsSync(d) ? readdirSync(d).filter((f) => /^f\d{5}\.(jpg|png)$/.test(f)).sort() : []);

// sans ces options, ffmpeg tronque au lieu d'arrondir et l'image s'assombrit un peu à chaque conversion
const EXACT = ":flags=accurate_rnd+full_chroma_int+full_chroma_inp+bicubic";

function extrait(fichier, id, reel) {
  const d = join(CACHE, "extrait", id);
  rmSync(d, { recursive: true, force: true });
  mkdirSync(d, { recursive: true });
  const alpha = extname(fichier) === ".webm";
  // le navigateur lit les JPEG en BT.601 pleine échelle : on convertit, sinon les couleurs glissent
  const coul = "scale=in_color_matrix=bt709:in_range=tv" + (alpha ? "" : ":out_color_matrix=bt601:out_range=pc") + EXACT;
  const filtre = reel ? `fps=${FPS},scale=1080:1920:force_original_aspect_ratio=increase:out_color_matrix=bt601:out_range=pc${EXACT},crop=1080:1920` : `fps=${FPS},${coul}`;
  execFileSync("ffmpeg", ["-v", "error", ...(alpha ? ["-c:v", "libvpx-vp9"] : []), "-i", fichier, "-vf", filtre, "-start_number", "0", ...(alpha ? ["-pix_fmt", "rgba"] : ["-q:v", "2"]), join(d, `f%05d.${alpha ? "png" : "jpg"}`)]);
  return d;
}
/** Dossier complet pour un plan ; une image manquante reprend la plus proche (utile pendant un rendu). */
function complete(d, id, n) {
  const l = images(d);
  if (!l.length) return null;
  const ext = l[0].slice(-3);
  if (l.length >= n) return { base: pathToFileURL(d).href + "/", ext, n, trous: 0 };
  const c = join(CACHE, "complete", id), num = l.map((f) => +f.slice(1, 6));
  rmSync(c, { recursive: true, force: true });
  mkdirSync(c, { recursive: true });
  for (let i = 0; i < n; i++) {
    const k = num.reduce((m, x, j) => (Math.abs(x - i) < Math.abs(num[m] - i) ? j : m), 0);
    symlinkSync(join(d, l[k]), join(c, `f${String(i).padStart(5, "0")}.${ext}`));
  }
  return { base: pathToFileURL(c).href + "/", ext, n, trous: n - l.length };
}
function pistes(dossiers) {
  for (const d of dossiers) {
    if (d.endsWith(".json")) { if (existsSync(d)) return JSON.parse(readFileSync(d, "utf8")); continue; }
    if (!existsSync(d)) continue;
    const p = {};
    for (const f of readdirSync(d).filter((f) => /^pistes.*\.json$/.test(f))) Object.assign(p, JSON.parse(readFileSync(join(d, f), "utf8")));
    const n = Math.max(-1, ...Object.keys(p).map(Number)) + 1;
    if (n > 0) return Array.from({ length: n }, (_, i) => p[i] || p[i - 1] || p[i + 1] || {});
  }
  return null;
}
const SOURCES = {}, PISTES = {};
for (const [id, n] of Object.entries(attendus)) {
  const rendu = join(PROJET, "rendu", id), prov = process.env.PROVISOIRE ? join(process.env.PROVISOIRE, id) : null;
  const reel = ["mp4", "mov", "MP4", "MOV"].map((e) => join(PROJET, "plans", "reel", `${id}.${e}`)).find(existsSync);
  const fourni = ["mp4", "webm"].map((e) => join(PROJET, "plans", `${id}.${e}`)).find(existsSync);
  let s = null, d = "";
  if (reel) { s = complete(extrait(reel, id, true), id, n); d = "vraies images"; }
  else if (images(rendu).length >= n || (images(rendu).length && !fourni && !(prov && images(prov).length))) { s = complete(rendu, id, n); d = "rendu Blender"; }
  else if (fourni) { s = complete(extrait(fourni, id, false), id, n); d = "plan fourni"; }
  else if (prov && images(prov).length) { s = complete(prov, id, n); d = "provisoire"; }
  // avec de vraies images, les lumières suivies ne sont dessinées que si leurs positions ont été relevées (reel/<plan>.json)
  const q = pistes(reel ? [join(PROJET, "plans", "reel", `${id}.json`)] : [join(PROJET, "plans", `${id}.json`), rendu]);
  if (s) SOURCES[id] = s;
  if (q) PISTES[id] = q;
  console.log(`${id.padEnd(16)} ${s ? `${d}${s.trous ? ` (${s.trous} images manquantes, comblées)` : ""}` : "AUCUNE IMAGE"}`);
}

// ---------------------------------------------------------------- volume des voix (ondes du micro)
const VOLUMES = {};
for (const v of SC.voix) {
  const b = readFileSync(join(PROJET, "voix", `${v.id}.wav`)), pas = 48000 / FPS, n = Math.floor((b.length - 44) / 2 / pas), r = [];
  for (let i = 0; i < n; i++) { let s = 0; for (let j = 0; j < pas; j++) { const x = b.readInt16LE(44 + 2 * Math.floor(i * pas + j)) / 32768; s += x * x; } r.push(Math.sqrt(s / pas)); }
  const m = [...r].sort((a, c) => a - c)[Math.floor(r.length * 0.92)] || 1;
  VOLUMES[v.id] = r.map((x) => Math.min(1, x / m));
}

// ---------------------------------------------------------------- pages
async function ouvre(nav) {
  const page = await nav.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on("pageerror", (e) => console.error("ERREUR PAGE", e.message));
  page.on("console", (m) => m.type() === "error" && console.error("console :", m.text()));
  await page.addInitScript((d) => Object.assign(window, d), { SCENARIO: SC, SOURCES, PISTES, VOLUMES });
  await page.goto(pathToFileURL(join(ICI, "index.html")).href);
  await page.evaluate(() => window.PRET);
  return page;
}
const nav = await chromium.launch({ args: ["--allow-file-access-from-files"] });
const stills = opt("stills");
if (stills) {
  const d = join(CACHE, "controle");
  mkdirSync(d, { recursive: true });
  const ts = stills.split(",").map(Number);
  let k = 0;
  await Promise.all(Array.from({ length: Math.min(jobs, ts.length) }, async () => {
    const page = await ouvre(nav);
    while (k < ts.length) {
      const t = ts[k++];
      await page.evaluate((x) => window.seek(x), t);
      await page.screenshot({ path: join(d, `t${t.toFixed(2).padStart(5, "0")}.png`) });
    }
  }));
  await nav.close();
  console.log(d);
} else {
  const de = Math.round(Number(opt("de", 0)) * FPS), a = Math.round(Number(opt("a", SC.duree)) * FPS), entier = de === 0 && a === Math.round(SC.duree * FPS);
  const d = join(CACHE, "images");
  rmSync(d, { recursive: true, force: true });
  mkdirSync(d, { recursive: true });
  let k = de, fait = 0;
  const t0 = Date.now();
  await Promise.all(Array.from({ length: jobs }, async () => {
    const page = await ouvre(nav);
    while (k < a) {
      const f = k++;
      await page.evaluate((x) => window.seek(x), f / FPS);
      await page.screenshot({ path: join(d, `f${String(f - de).padStart(5, "0")}.jpg`), type: "jpeg", quality: 96 });
      if (++fait % 150 === 0) console.log(`${fait}/${a - de} images, ${Math.round((Date.now() - t0) / 1000)} s`);
    }
    await page.close();
  }));
  await nav.close();
  const ffmpeg = (l) => new Promise((ok, non) => spawn("ffmpeg", ["-y", "-v", "error", ...l], { stdio: "inherit" }).on("exit", (c) => (c ? non(new Error(`ffmpeg ${c}`)) : ok())));
  const sortie = (wav, mp4) => ffmpeg(["-framerate", String(FPS), "-i", join(d, "f%05d.jpg"), ...(existsSync(wav) ? ["-ss", String(de / FPS), "-i", wav, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k", "-shortest"] : []),
    "-c:v", "libx264", "-preset", "slow", "-crf", "21", "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-vf", "scale=in_color_matrix=bt601:in_range=pc:out_color_matrix=bt709:out_range=tv" + EXACT, "-movflags", "+faststart", mp4]);
  const S = join(PROJET, "son");
  if (entier) {
    await sortie(join(S, "mixage.wav"), join(PROJET, "nuraq-pov.mp4"));
    if (existsSync(join(S, "mixage-sans-choeur.wav"))) {
      await ffmpeg(["-i", join(PROJET, "nuraq-pov.mp4"), "-i", join(S, "mixage-sans-choeur.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", join(PROJET, "nuraq-pov-sans-choeur.mp4")]);
    }
  } else await sortie(join(S, "mixage.wav"), join(CACHE, "extrait.mp4"));
  console.log("terminé", Math.round((Date.now() - t0) / 1000), "s");
}
