// Takes the poster of the avatar from the live scene, so picture and 3D match exactly.
// Run while the dev server is up:  node art/avatar/poster.mjs [url]
// Needs Edge or Chrome; set BROWSER to its path if it is not found.
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const url = process.argv[2] ?? "http://localhost:5173/";
const target = fileURLToPath(new URL("../../public/avatar/ziya.webp", import.meta.url));
const SIZE = 700; // CSS pixels; saved at 1.6 times that

const browser = [
  process.env.BROWSER,
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  "/usr/bin/google-chrome",
].find((path) => path && existsSync(path));
if (!browser) throw new Error("No Edge or Chrome found: set BROWSER");

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const profile = mkdtempSync(join(tmpdir(), "poster-"));
const port = 9300 + Math.floor(Math.random() * 500);
const running = spawn(browser, ["--headless=new", "--no-first-run", `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`, "about:blank"], {
  stdio: "ignore",
});

try {
  let page;
  for (let i = 0; i < 60 && !page; i++) {
    await sleep(150);
    page = await fetch(`http://127.0.0.1:${port}/json`)
      .then((answer) => answer.json())
      .then((list) => list.find(({ type }) => type === "page"))
      .catch(() => null);
  }
  const socket = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve) => (socket.onopen = resolve));
  const waiting = new Map();
  socket.onmessage = ({ data }) => {
    const { id, result, error } = JSON.parse(data);
    waiting.get(id)?.(result ?? error);
  };
  let id = 0;
  const send = (method, params = {}) =>
    new Promise((resolve) => {
      waiting.set(++id, resolve);
      socket.send(JSON.stringify({ id, method, params }));
    });
  const run = async (expression) => (await send("Runtime.evaluate", { expression, returnByValue: true })).result?.value;

  await send("Page.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1.6, mobile: false });
  await send("Emulation.setDefaultBackgroundColorOverride", { color: { r: 0, g: 0, b: 0, a: 0 } });
  await send("Page.navigate", { url });
  const ready = "!!document.querySelector('canvas') && !!document.querySelector('.object-bottom.opacity-0')";
  for (let i = 0; !(await run(ready)); i++) {
    if (i > 100) throw new Error("The scene did not start");
    await sleep(200);
  }
  // Nothing but the scene, in a square, in front of nothing
  await run(`(() => {
    Math.random = () => 0.99; // long pauses between blinks
    const scene = document.querySelector('.object-bottom.opacity-0').parentElement;
    document.body.append(scene);
    document.getElementById('root').style.display = 'none';
    scene.style.cssText = 'position:fixed;left:0;top:0;width:${SIZE}px;height:${SIZE}px';
    scene.querySelector('img').remove();
    for (const part of [document.documentElement, document.body]) part.style.background = 'none';
  })()`);
  await send("Input.dispatchMouseEvent", { type: "mouseMoved", x: SIZE / 2, y: SIZE * 0.35 }); // looks straight ahead
  await sleep(3500);
  const { data } = await send("Page.captureScreenshot", {
    format: "webp",
    quality: 84,
    clip: { x: 0, y: 0, width: SIZE, height: SIZE, scale: 1 },
  });
  writeFileSync(target, Buffer.from(data, "base64"));
  console.log("Saved", target);
  await send("Browser.close");
} finally {
  running.kill();
  await sleep(500);
  rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
}
