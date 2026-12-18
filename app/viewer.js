import * as T from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { LDrawLoader } from "three/addons/loaders/LDrawLoader.js";
import { LDrawConditionalLineMaterial } from "three/addons/materials/LDrawConditionalLineMaterial.js";

let cached,
  source,
  dispose,
  version = 0;
export function closeViewer() {
  version++;
  dispose?.();
  dispose = null;
}
export async function view(node, mid, k, only) {
  closeViewer();
  const seq = version;
  const msg = node.querySelector(".loading");
  try {
    if (mid !== source) {
      source = mid;
      cached = fetch("/api/model/" + mid + "/geometry.json").then((r) =>
        r.json(),
      );
    }
    const [files, instances] = await cached;
    if (seq !== version) return;
    const [aid, step] = k.split(":"),
      [name, color] = instances[aid];
    const prev = [],
      next = [];
    let i = 1;
    for (let line of files[name].split("\n")) {
      line = line.trim();
      if (/^0\s+(STEP|ROTSTEP)\b/i.test(line)) i++;
      if (i > +step || !/^1\s/.test(line)) continue;
      line = line.replace(/^1\s+16\s+/, "1 " + color + " ");
      const w = line.split(/\s+/),
        part = w.slice(14).join(" ").toLowerCase().replaceAll("\\", "/");
      if (i < +step || (only && (part !== only.id || w[1] !== only.code)))
        prev.push(line);
      else next.push(line);
    }
    const urls = new Map(),
      manager = new T.LoadingManager();
    manager.setURLModifier((path) => {
      const key = path
        .toLowerCase()
        .replaceAll("\\", "/")
        .replace(/^(parts\/|p\/)+/, "");
      if (!Object.hasOwn(files, key)) throw Error("Missing geometry");
      if (!urls.has(key))
        urls.set(key, URL.createObjectURL(new Blob([files[key]])));
      return urls.get(key);
    });
    const loader = new LDrawLoader(manager).setConditionalLineMaterial(
      LDrawConditionalLineMaterial,
    );
    let fresh, old;
    try {
      await loader.preloadMaterials("ldconfig.ldr");
      const parse = (rows) =>
        new Promise((ok, fail) =>
          loader.parse("0 Build step\n" + rows.join("\n") + "\n", ok, fail),
        );
      fresh = await parse(next);
      if (seq !== version) return;
      old = prev.length ? await parse(prev) : new T.Group();
    } finally {
      urls.forEach((u) => URL.revokeObjectURL(u));
    }
    if (seq !== version) return;
    const renderer = new T.WebGLRenderer({
      antialias: true,
      alpha: true,
      preserveDrawingBuffer: true,
    });
    const canvas = renderer.domElement;
    renderer.setPixelRatio(Math.min(2, devicePixelRatio));
    node.prepend(canvas);
    const scene = new T.Scene(),
      camera = new T.PerspectiveCamera(36, 1, 0.1, 60000);
    const controls = new OrbitControls(camera, canvas);
    const light = new T.DirectionalLight(0xffffff, 2);
    light.position.set(2, 4, 3);
    fresh.rotation.x = old.rotation.x = Math.PI;
    scene.add(fresh, old, light, new T.HemisphereLight(0xffffff, 0xd9e2ff, 2));
    const box = (g) => new T.Box3().setFromObject(g);
    const span = (g) => box(g).getSize(new T.Vector3()).length();
    if (!span(fresh)) throw Error("No geometry");
    const grey = new T.MeshStandardMaterial({
      color: 0x899eba,
      transparent: true,
      opacity: 0.32,
      side: T.DoubleSide,
    });
    let mode = 0;
    old.traverse((o) => {
      if (o.material) o.original = o.material;
    });
    const large = span(scene) > 650;
    fresh.traverse((o) => {
      if (large && o.isLineSegments) o.visible = false;
    });
    function draw() {
      renderer.render(scene, camera);
    }
    function shade() {
      old.visible = mode !== 2;
      old.traverse((o) => {
        if (o.original) {
          o.material = mode === 0 ? grey : o.original;
          o.visible = o.isMesh || (mode === 1 && !large);
        }
      });
      node.querySelector("[data-v=shade]").textContent = [
        "Faded",
        "Solid",
        "Hidden",
      ][mode];
      draw();
    }
    function frame(obj) {
      box(obj).getCenter(controls.target);
      const upper =
        box(fresh).getCenter(new T.Vector3()).y >=
        box(scene).getCenter(new T.Vector3()).y;
      const dist = (span(obj) * 1.65) / Math.min(1, camera.aspect);
      camera.position
        .copy(controls.target)
        .addScaledVector(
          new T.Vector3(1, upper ? 1.3 : -1.3, 1.5).normalize(),
          dist,
        );
      controls.update();
      draw();
    }
    const resize = () => {
      renderer.setSize(node.clientWidth, node.clientHeight, false);
      camera.aspect = node.clientWidth / node.clientHeight;
      camera.updateProjectionMatrix();
      draw();
    };
    const ro = new ResizeObserver(resize);
    ro.observe(node);
    controls.addEventListener("change", draw);
    resize();
    shade();
    frame(only ? fresh : scene);
    msg.hidden = true;
    node.onclick = (e) => {
      const btn = e.target.closest("[data-v]"),
        a = btn?.dataset.v;
      if (a === "shade") {
        mode = (mode + 1) % 3;
        shade();
      }
      if (a === "new") frame(fresh);
      if (a === "all") frame(scene);
      if (a === "freeze") {
        controls.enabled = !controls.enabled;
        btn.textContent = controls.enabled ? "Freeze" : "Rotate";
        canvas.style.touchAction = controls.enabled ? "none" : "auto";
      }
    };
    dispose = () => {
      ro.disconnect();
      controls.dispose();
      scene.traverse((o) => {
        o.geometry?.dispose();
        for (const m of [o.material, o.original].flat()) m?.dispose();
      });
      renderer.dispose();
      renderer.forceContextLoss();
      canvas.remove();
      node.onclick = null;
    };
  } catch (e) {
    if (seq === version) {
      cached = null;
      source = null;
      msg.textContent =
        "Preview unavailable. Check WebGL and reload or open the source model.";
      console.error(e);
    }
  }
}
