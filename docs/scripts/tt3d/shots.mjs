// Screenshot a GDS in the (patched) TinyTapeout 3D viewer. Run by render_tt.sh.
//   node shots.mjs <puppeteer-core dir> <viewer url> <shots.json> <out dir> [only-shot-name...]
import { createRequire } from 'node:module';
import fs from 'node:fs';
import path from 'node:path';

const [, , modDir, baseUrl, specFile, outDir, ...only] = process.argv;
const puppeteer = createRequire(path.resolve(modDir, 'x.js'))('puppeteer-core');
const spec = JSON.parse(fs.readFileSync(specFile, 'utf8'));
fs.mkdirSync(outDir, { recursive: true });

const browser = await puppeteer.launch({
  executablePath: process.env.CHROME || '/usr/bin/google-chrome',
  headless: true,
  protocolTimeout: 600000,
  // GPU WebGL in headless Chrome on Linux. Do not add --enable-features=Vulkan: it breaks context creation.
  // Without a Vulkan GPU set CHROME_ARGS="--use-angle=swiftshader --enable-unsafe-swiftshader" (slow).
  args: (process.env.CHROME_ARGS || '--use-angle=vulkan --ignore-gpu-blocklist').split(' '),
});

try {
  for (const shot of spec.shots) {
    if (only.length && !only.includes(shot.name)) continue;
    const page = await browser.newPage();
    const [w, h] = shot.size || spec.size;
    await page.setViewport({ width: w, height: h, deviceScaleFactor: 2 });
    const errors = [];
    page.on('pageerror', (e) => errors.push(String(e)));
    await page.goto(`${baseUrl}/?pdk=sky130A&url=${encodeURIComponent(`${baseUrl}/${shot.gds}`)}`);
    await page.waitForFunction('window.__ttReady && !window.__tt.animating', { timeout: 300000 });
    // Hide the viewer's own panels so only the 3D canvas is captured.
    await page.addStyleTag({
      content: `body > :not(#MAIN_RENDERER):not(.label3d) { display: none !important; }
        #MAIN_RENDERER { display: block !important; }
        .label3d { position: fixed; transform: translateY(-50%); padding-left: 34px; white-space: nowrap;
                   font: 600 26px/1 sans-serif; color: #f2f2f2; }
        .label3d::before { content: ''; position: absolute; left: 0; top: 50%; width: 27px; border-top: 1px solid #bbb; }`,
    });
    const info = await page.evaluate((s) => {
      const tt = window.__tt;
      const { THREE, camera, renderer, GDS } = tt;
      if (s.separate) tt.setSeparation(s.separate);
      // Camera given as: target point, azimuth (deg, 0 = from the south), elevation (deg), distance.
      const [tx, ty, tz] = s.target;
      const az = (s.azimuth * Math.PI) / 180;
      const el = (s.elevation * Math.PI) / 180;
      camera.fov = s.fov || 35;
      camera.near = 0.05;
      camera.position.set(
        tx + s.distance * Math.cos(el) * Math.sin(az),
        ty - s.distance * Math.cos(el) * Math.cos(az),
        tz + s.distance * Math.sin(el),
      );
      if (s.elevation > 89) camera.up.set(0, 1, 0);
      else camera.up.set(0, 0, 1);
      camera.lookAt(tx, ty, tz);
      camera.updateProjectionMatrix();
      tt.controls.enabled = false;
      // Text labels pinned to points of the model (layout micrometres), with a thin leader to the text.
      camera.updateMatrixWorld();
      for (const [text, x, y, z] of s.labels || []) {
        const v = new THREE.Vector3(x, y, z).project(camera);
        const div = document.createElement('div');
        div.className = 'label3d';
        div.textContent = text;
        div.style.left = `${((v.x + 1) / 2) * window.innerWidth}px`;
        div.style.top = `${((1 - v.y) / 2) * window.innerHeight}px`;
        document.body.appendChild(div);
      }
      const box = GDS.root_node.scene_bounding_box;
      const gl = renderer.getContext();
      const ext = gl.getExtension('WEBGL_debug_renderer_info');
      return {
        gpu: ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : 'unknown',
        bbox: [...box.min.toArray(), ...box.max.toArray()].map((v) => +v.toFixed(2)),
      };
    }, shot);
    await page.waitForFunction(
      (sep) => Math.abs(window.__tt.separation - sep) < 0.001,
      { timeout: 120000 },
      shot.separate || 0,
    );
    await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
    await page.screenshot({ path: path.join(outDir, `${shot.name}.png`) });
    console.log(shot.name, JSON.stringify(info), errors.length ? `ERRORS ${errors}` : 'ok');
    await page.close();
  }
} finally {
  await browser.close();
}
