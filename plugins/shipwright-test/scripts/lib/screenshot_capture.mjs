// Capture screenshots for the Test-phase screenshot check (screenshot_check.py).
//
// node screenshot_capture.mjs --project <dir> --jobs <jobs.json> [--width 1280 --height 800]
//
// jobs.json: [{"url": "http://localhost:3000/login", "out": "<abs png path>", "viewport": {"width": 390, "height": 800}, "steps": [{"click": "#tab-queue"}]}, ...]
// optional "viewport" is that job's own size (a phone screen); without it the --width/--height default applies. The approved and built shot of one screen get the same one.
// optional "steps" bring a served page into a state before the shot: {"click": sel} | {"fill": [sel, text]} | {"wait_for": sel}.
// Nothing is injected into the page (no style/script tag): the app's own Content-Security-Policy cannot block the capture.
// url may be http(s):// (the built app) or file:// (the approved design screens). Every shot is the
// fixed viewport (default 1280x800, per job when it declares one; no full-page), animations off, so both sides have the same pixel size.
// `playwright` is resolved from the PROJECT (where playwright_setup installed it), not from here.
// stdout: one JSON object {"ok": bool, "captured": [...], "errors": [{"out","error"}]}.
import { createRequire } from "node:module";
import { createHash } from "node:crypto";
import { closeSync, constants, fstatSync, lstatSync, openSync, readFileSync, readSync, realpathSync } from "node:fs";
import { dirname, extname, isAbsolute, join, relative, resolve } from "node:path";

function arg(name, fallback) {
  const i = process.argv.indexOf(`--${name}`);
  return i > 0 && process.argv[i + 1] ? process.argv[i + 1] : fallback;
}

const project = resolve(arg("project", "."));
const jobs = JSON.parse(readFileSync(arg("jobs"), "utf-8"));
const viewport = { width: Number(arg("width", "1280")), height: Number(arg("height", "800")) };
const result = { ok: true, captured: [], errors: [] };

let chromium;
// Playwright lives where playwright_setup.py installed it: the project root, or a service dir in a multi-service repo.
const searchDirs = [project, ...process.argv.flatMap((a, i, all) => (a === "--search" && all[i + 1] ? [resolve(all[i + 1])] : []))];
const failures = [];
for (const dir of searchDirs) {
  try {
    const req = createRequire(join(dir, "package.json"));
    let pw;
    try { pw = req("playwright"); } catch { pw = req("@playwright/test"); }
    chromium = pw.chromium;
    break;
  } catch (e) {
    failures.push(`${dir}: ${String(e.message).split(String.fromCharCode(10))[0]}`);
  }
}
if (!chromium) {
  console.log(JSON.stringify({ ok: false, captured: [], errors: [{ out: "", error: `playwright not resolvable from ${failures.join("; ")}` }] }));
  process.exit(0);
}

let browser;
try {
  browser = await chromium.launch();
} catch (e) {
  console.log(JSON.stringify({ ok: false, captured: [], errors: [{ out: "", error: `browser did not launch (run playwright_setup.py): ${String(e.message || e).split(/\r?\n/)[0].slice(0, 200)}` }] }));
  process.exit(0);
}
// Iterate mockups run on a synthetic origin, without credentials or network.
// Relative assets are served only from the selected HTML file's directory.
const mockupMedia = {
  '.html': 'text/html', '.htm': 'text/html', '.css': 'text/css',
  '.js': 'text/javascript', '.jsx': 'text/javascript', '.mjs': 'text/javascript',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.jpeg': 'image/jpeg', '.jpg': 'image/jpeg',
  '.webp': 'image/webp', '.gif': 'image/gif', '.ico': 'image/x-icon',
  '.woff': 'font/woff', '.woff2': 'font/woff2', '.ttf': 'font/ttf',
};

const MAX_MOCKUP_BYTES = 16 * 1024 * 1024;

function readMockupAsset(file) {
  const fd = openSync(file, constants.O_RDONLY | (constants.O_NOFOLLOW ?? 0) | (constants.O_NONBLOCK ?? 0));
  try {
    // Check and read the same file handle; never reopen a checked path.
    const info = fstatSync(fd, { bigint: true });
    if (!info.isFile() || info.size > BigInt(MAX_MOCKUP_BYTES)) throw new Error("invalid mockup asset");
    // Recheck the resolved name and its identity before reading any bytes.
    const named = lstatSync(file, { bigint: true });
    if (!named.isFile() || named.dev !== info.dev || named.ino !== info.ino || realpathSync(file) !== file) {
      throw new Error("mockup asset changed during open");
    }
    const size = Number(info.size);
    const body = Buffer.alloc(size + 1);
    let n = 0;
    while (n < body.length) {
      const count = readSync(fd, body, n, body.length - n, null);
      if (!count) break;
      n += count;
    }
    if (n !== size) throw new Error("mockup asset changed size while reading");
    return body.subarray(0, n);
  } finally {
    closeSync(fd);
  }
}

async function mockupOrigin(context, filename, inputs, missing) {
  const document = realpathSync(filename);
  const directory = dirname(document);
  const origin = "https://mockup.invalid";
  await context.route("**/*", async route => {
    const request = route.request();
    const url = new URL(request.url());
    const unavailable = () => { missing.add(request.resourceType()); return route.abort(); };
    if (url.origin !== origin || request.method() !== "GET") return unavailable();
    try {
      const file = realpathSync(resolve(directory, `.${decodeURIComponent(url.pathname)}`));
      const rel = relative(directory, file);
      if (!rel || isAbsolute(rel) || rel === ".." || rel.startsWith("../") || rel.startsWith("..\\")) return unavailable();
      const contentType = mockupMedia[extname(file).toLowerCase()];
      if (!contentType) return unavailable();
      const body = readMockupAsset(file);
      const digest = createHash("sha256").update(body).digest("hex");
      if (inputs[file] && inputs[file] !== digest) return unavailable();
      inputs[file] = digest;
      return await route.fulfill({ body, contentType, headers: {
        "Content-Security-Policy": "default-src 'self' data: blob:; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'none'; form-action 'none'; object-src 'none'"
      } });
    } catch {
      return unavailable();
    }
  });
  return `${origin}/${encodeURIComponent(relative(directory, document))}`;
}

try {
  for (const job of jobs) {
    // One context per job: a step that saves state (localStorage, cookies, a submitted form) never reaches the next screen.
    // A job's own viewport must be whole numbers inside screenshot_viewport.py's bounds; anything else fails THIS job (never a silent default size).
    const vp = job.viewport;
    if (vp !== undefined && !(vp && Number.isInteger(vp.width) && vp.width >= 240 && vp.width <= 3840 && Number.isInteger(vp.height) && vp.height >= 320 && vp.height <= 4000)) {
      result.ok = false;
      result.errors.push({ out: job.out, error: "job viewport must be whole numbers, width 240-3840 and height 320-4000" });
      continue;
    }
    const jobViewport = vp ? { width: vp.width, height: vp.height } : viewport;
    const mockup = typeof job.mockupFile === "string";
    const context = await browser.newContext({ viewport: jobViewport, deviceScaleFactor: 1, reducedMotion: "reduce",
      ...(mockup ? { offline: true, serviceWorkers: "block" } : {}) });
    try {
      const inputs = {};
      const missing = new Set();
      const url = mockup ? await mockupOrigin(context, job.mockupFile, inputs, missing) : job.url;
      const page = await context.newPage();
      let consoleErrors = 0;
      if (job.observeConsole) {
        page.on("console", message => { if (message.type() === "error") consoleErrors++; });
        page.on("pageerror", () => { consoleErrors++; });
      }
      const response = await page.goto(url, { waitUntil: "load", timeout: 30000 });
      if (response && !response.ok()) throw new Error(`HTTP ${response.status()} for the requested screen`);
      const expected = job.observeConsole ? new URL(job.expectedUrl || url) : null;
      if (expected && (!response || new URL(page.url()).origin !== expected.origin)) {
        throw new Error("built entry route did not stay on the test origin");
      }
      await page.waitForLoadState("networkidle", { timeout: 10000 }).catch(() => {});
      // Steps run in order, 10 s each; one that cannot run fails THIS job (never a silent shot of the initial state).
      for (const [i, step] of (job.steps || []).entries()) {
        try {
          if (step.click) await page.click(step.click, { timeout: 10000 });
          else if (step.fill) await page.fill(step.fill[0], String(step.fill[1]), { timeout: 10000 });
          else if (step.wait_for) await page.waitForSelector(step.wait_for, { timeout: 10000 });
        } catch (e) {
          throw new Error(`step ${i + 1} ${JSON.stringify(step)} failed: ${String(e.message || e).split(String.fromCharCode(10))[0].slice(0, 160)}`);
        }
        await page.waitForLoadState("networkidle", { timeout: 5000 }).catch(() => {});
      }
      await page.evaluate(() => document.fonts.ready).catch(() => {});
      if (job.steps && job.steps.length) {  // no hover or focus ring left by the steps (the design screen has none)
        await page.mouse.move(0, 0);
        await page.evaluate(() => document.activeElement && document.activeElement.blur && document.activeElement.blur()).catch(() => {});
      }
      // Playwright's own switches, not an injected <style>: an inline style is blocked by a page CSP (style-src without 'unsafe-inline').
      if (job.ready) await page.waitForSelector(job.ready, { state: "visible", timeout: 10000 });
      const verifyRoute = () => {
        if (!expected) return;
        const actual = new URL(page.url());
        const canonicalPath = url => url.pathname.replace(/\/$/, "") || "/";
        if (actual.origin !== expected.origin || canonicalPath(actual) !== canonicalPath(expected)) {
          throw new Error("built capture did not reach the expected screen route");
        }
      };
      verifyRoute();
      await page.screenshot({ path: job.out, fullPage: false, animations: "disabled", caret: "hide" });
      verifyRoute();
      if (job.observeConsole) (result.consoleErrors ??= {})[job.out] = consoleErrors;
      if (mockup) {
        if (missing.size) throw new Error(`mockup required unavailable resources: ${[...missing].sort().join(", ")}`);
        (result.mockupInputs ??= {})[job.out] = inputs;
      }
      result.captured.push(job.out);
    } catch (e) {
      result.ok = false;
      result.errors.push({ out: job.out, error: String(e.message || e).slice(0, 300) });
    } finally {
      await context.close();
    }
  }
} finally {
  await browser.close();
}
console.log(JSON.stringify(result));
