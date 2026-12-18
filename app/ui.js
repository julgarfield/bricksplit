import {
  Camera,
  ScanLine,
  Sun,
  Moon,
  Users,
  ArrowRight,
  ArrowLeft,
  ArrowUpRight,
  Plus,
  Minus,
  X,
  ImagePlus,
  Search,
  Check,
  Copy,
  Share2,
  ChevronRight,
  ChevronLeft,
  Box,
  Boxes,
  LayoutGrid,
  BookOpen,
  RefreshCw,
  Pause,
  Play,
  Link,
  Focus,
  RotateCcw,
  Upload,
  Clock3,
  Layers,
  Hand,
  Lock,
  WifiOff,
  createIcons,
} from "lucide";
import { view, closeViewer } from "./viewer";
const icons = {
  Camera,
  ScanLine,
  Sun,
  Moon,
  Users,
  ArrowRight,
  ArrowLeft,
  ArrowUpRight,
  Plus,
  Minus,
  X,
  ImagePlus,
  Search,
  Check,
  Copy,
  Share2,
  ChevronRight,
  ChevronLeft,
  Box,
  Boxes,
  LayoutGrid,
  BookOpen,
  RefreshCw,
  Pause,
  Play,
  Link,
  Focus,
  RotateCcw,
  Upload,
  Clock3,
  Layers,
  Hand,
  Lock,
  WifiOff,
};
const $ = (id) => document.getElementById(id),
  main = $("main"),
  sheet = $("sheet");
const icon = (n) => '<i data-lucide="' + n + '"></i>';
const paint = () => createIcons({ icons });
const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const btn = (act, label, cls = "", v = "") =>
  `<button class="${cls}" data-do="${act}" data-vl="${esc(v)}">${label}</button>`;
const input = (name, extra) => `<input id="${name}" ${extra}>`;
const fmt = (s) =>
  Math.floor(s / 3600)
    ? Math.floor(s / 3600) + "h " + Math.floor((s / 60) % 60) + "m"
    : Math.max(1, Math.round(s / 60)) + " min";
const nf = (n) => n.toLocaleString("en-US");
const colors = [
  "#3459ee",
  "#e45631",
  "#009987",
  "#943edf",
  "#cc397d",
  "#956000",
  "#1786a4",
  "#55720c",
  "#af3d1d",
  "#6253c5",
  "#21734b",
  "#ad3771",
];
let room,
  ws,
  meta,
  tasks,
  code,
  token,
  tab = "build",
  online = false,
  inspect,
  part,
  viewerKey,
  flow = 0,
  setup,
  stream,
  notifier,
  joining;
let theme =
  localStorage.theme ||
  (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
const api = async (path, body, auth = "") => {
  const form = body instanceof FormData;
  const r = await fetch(
    "/api/" + path,
    body
      ? {
          method: "POST",
          headers: {
            ...(!form && { "Content-Type": "application/json" }),
            ...(auth && { Authorization: auth }),
          },
          body: form ? body : JSON.stringify(body),
        }
      : {},
  );
  const data = await r.json();
  if (!r.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : "Please check the details and retry.",
    );
  return data;
};
function notify(text) {
  $("toast").textContent = text;
  $("toast").classList.add("show");
  clearTimeout(notifier);
  notifier = setTimeout(() => $("toast").classList.remove("show"), 4000);
}
function err(e) {
  notify(e.message || "Connection interrupted. Please retry.");
}
function header(live = false) {
  document.documentElement.dataset.theme = theme;
  $("controls").innerHTML =
    btn(
      "theme",
      icon(theme === "dark" ? "sun" : "moon") +
        "<span class=sr>Switch theme</span>",
      "ghost round",
    ) +
    (live
      ? btn("invite", icon("users") + room.code, "outline")
      : btn("join", icon("users") + "Join room", "outline"));
  paint();
}
function dialog(title, content) {
  sheet.innerHTML =
    `<div class="row between"><h2>${esc(title)}</h2>${btn("close", icon("x") + "<span class=sr>Close</span>", "round ghost")}</div>` +
    content;
  paint();
  if (!sheet.open) sheet.showModal();
}
function stop() {
  stream?.getTracks().forEach((t) => t.stop());
  stream = null;
}
sheet.onclose = stop;
function loading(text) {
  main.innerHTML = '<div class="loader"><b></b>' + esc(text) + "</div>";
}
function product(s, small = false) {
  return `<button class="${small ? "item" : "product"}" data-do="set" data-vl="${s.id}"><div class=pic><img alt="" src="/api/photo/${s.id}" onerror="this.hidden=true"></div><div><small>#${s.id.split("-")[0]} · ${nf(s.pieces)} pieces</small><h3>${esc(s.name)}</h3></div>${icon(small ? "chevron-right" : "arrow-up-right")}</button>`;
}
const searchBox = () =>
  `<form id=find class=search>${icon("search")}${input("query", 'type=search autocomplete=off placeholder="Search by set number or name" aria-label="Set number or name"')}<button class="round ghost" aria-label="Search">${icon("arrow-right")}</button></form><div id=results></div>`;
function wireSearch() {
  let timer,
    serial = 0;
  const run = async () => {
    const q = $("query").value.trim(),
      n = ++serial;
    if (!q) {
      $("results").innerHTML = "";
      return;
    }
    try {
      const rows = await api("search?q=" + encodeURIComponent(q));
      if (n !== serial || !$("results")) return;
      $("results").innerHTML =
        rows
          .slice(0, 6)
          .map((s) => product(s, true))
          .join("") || "<p>No catalog match. Check the number on the box.</p>";
      paint();
    } catch (e) {
      err(e);
    }
  };
  $("find").onsubmit = (e) => {
    e.preventDefault();
    run();
  };
  $("query").oninput = () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      if ($("query")) run();
    }, 260);
  };
}
function home() {
  const id = localStorage.last;
  main.innerHTML = `<section class=hero><div class=heroText><div class=eyebrow>${icon("scan-line")} BOX SCANNER</div><h1>Build together.</h1><p>Scan a set to split the build with friends.</p><div class=actions>${btn("camera", icon("camera") + "Scan box", "white")}${btn("photo", icon("image-plus") + "Upload photo", "glass")}</div></div><img src="/scan.svg" class=art alt=""></section>
 ${searchBox()}
 ${id && localStorage["room" + id] ? btn("resume", icon("refresh-cw") + "Resume room " + esc(id) + icon("arrow-right"), "resume", id) : ""}
 <div class="row between section"><h2>Featured sets</h2><span class=sub>Ready to plan</span></div><div class=products id=featured></div>
 <footer>Photos are read on the host and never saved by BrickSplit.<br>Catalog by Rebrickable · Models by the LDraw community</footer>`;
  wireSearch();
  Promise.all(["10356", "31157", "10362"].map((n) => api("search?q=" + n)))
    .then((rows) => {
      if ($("featured")) {
        $("featured").innerHTML = rows.map((rs) => product(rs[0])).join("");
        paint();
      }
    })
    .catch(err);
  paint();
}
function pick(accept, fn, capture = false) {
  const f = document.createElement("input");
  f.type = "file";
  f.accept = accept;
  if (capture) f.capture = "environment";
  f.onchange = () => {
    if (f.files[0]) fn(f.files[0]);
  };
  f.click();
}
async function camera() {
  if (!navigator.mediaDevices?.getUserMedia)
    return pick("image/*", recognize, true);
  dialog(
    "Scan the box",
    "<div class=camera><video id=video playsinline autoplay muted></video></div><p>Include the printed set number. Keep the box steady.</p>" +
      btn("snap", icon("camera") + "Capture", "primary wide") +
      btn("photo", "Choose a photo", "ghost wide"),
  );
  try {
    const feed = await navigator.mediaDevices.getUserMedia({
      video: {
        facingMode: { ideal: "environment" },
        width: { ideal: 1920 },
        height: { ideal: 1440 },
      },
    });
    if (!sheet.open || !$("video")) {
      feed.getTracks().forEach((t) => t.stop());
      return;
    }
    stream = feed;
    $("video").srcObject = stream;
  } catch {
    sheet.close();
    notify("Camera unavailable. Choose a photo or use manual search.");
  }
}
function snap() {
  const v = $("video"),
    c = document.createElement("canvas");
  if (!v.videoWidth) return;
  c.width = v.videoWidth;
  c.height = v.videoHeight;
  c.getContext("2d").drawImage(v, 0, 0);
  c.toBlob(recognize, "image/jpeg", 0.98);
  stop();
}
async function recognize(file) {
  if (!file) return;
  sheet.close();
  stop();
  const n = ++flow;
  loading("Reading the box on your local server…");
  try {
    const body = new FormData();
    body.append("file", file, "photo.jpg");
    const rows = await api("scan", body);
    if (n !== flow) return;
    if (rows.length) return confirmSet(rows[0], rows.slice(1, 5));
    home();
    notify("No match. Try the set number or name.");
    $("query").focus();
  } catch (e) {
    home();
    err(e);
  }
}
const back = () => btn("home", icon("arrow-left") + "Start over", "ghost back");
function confirmSet(s, other = []) {
  main.innerHTML = `<section class=narrow>${back()}<div class="card confirm"><img class=cover src="/api/photo/${s.id}" alt=""><small>SET #${s.id} · ${s.year}</small><h2>${esc(s.name)}</h2><p>${nf(s.pieces)} pieces</p>${btn("resolve", "Use this set " + icon("arrow-right"), "primary wide", s.id)}</div><h3>Different set?</h3>${searchBox()}${other.map((s) => product(s, true)).join("")}</section>`;
  wireSearch();
  paint();
}
async function resolve(sid, file) {
  const n = ++flow;
  loading("Checking the model and assembly steps…");
  try {
    const data = new FormData();
    if (file) data.append("file", file);
    const m = await api((file ? "upload/" : "resolve/") + sid, data);
    if (n !== flow) return;
    if (!m.id) {
      main.innerHTML = `<section class=narrow>${back()}<div class=card><h2>${m.status === "partial" ? "Incomplete instructions" : "Model unavailable"}</h2><p>${esc(m.reason)}</p><p>Choose a stepped MPD or LDR you can use. Its title or filename should begin with the set number.</p>${btn("upload", icon("upload") + "Upload model", "primary wide", sid)}<a class=text href="${esc(m.url)}" target="_blank">Check LDraw repository ↗</a></div></section>`;
      paint();
      return;
    }
    const ts = await api("model/" + m.id + "/tasks.json");
    if (n !== flow) return;
    meta = m;
    tasks = ts;
    setup = {
      team: [
        { name: "", speed: 1 },
        { name: "", speed: 1 },
      ],
      mode: "balanced",
      through: [],
      started: false,
    };
    config();
  } catch (e) {
    if (n === flow) {
      home();
      err(e);
    }
  }
}
function attribution() {
  return `<details class=info><summary>Model details · ${meta.status === "partial" ? "Partial support" : "Stepped model"}</summary><p>${esc(meta.source)} · ${esc(meta.author)}<br>${esc(meta.license)}</p><p>${meta.steps} steps · ${meta.assemblies} assemblies. Physical fit untested. Follow the booklet for uncertain joins.</p><a href="/api/model/${meta.id}/model.mpd" download>Source MPD</a> · <a target="_blank" href="https://www.lego.com/en-us/service/building-instructions/${meta.set.id.split("-")[0]}">Booklets ↗</a></details>`;
}
const badge = (i, name) =>
  `<b class=badge style="background:${colors[i]}">${esc(name?.trim()?.[0]?.toUpperCase() || i + 1)}</b>`;
const taskTitle = (k) => esc(tasks[k].name) + " · " + k;
function config() {
  const a = setup;
  main.innerHTML = `<section class=narrow>${back()}<h1>Set up your crew</h1><div class="row card compact"><img class=mini src="/api/photo/${meta.set.id}"><div><strong>${esc(meta.set.name)}</strong><br><small>#${meta.set.id} · ${meta.steps} steps</small></div></div>
 ${meta.warnings.map((w) => "<p class=warning>" + esc(w) + "</p>").join("")}${attribution()}
 <div class="row between section"><h3>Builders</h3><div class=row>${btn("remove", icon("minus"), "round outline")}<b>${a.team.length}</b>${btn("add", icon("plus"), "round outline")}</div></div>
 ${a.team
   .map(
     (b, i) =>
       `<div class="row field">${badge(i, b.name)}<input aria-label="Builder ${i + 1}" data-name="${i}" maxlength=24 placeholder="${i ? "Builder " + (i + 1) : "Your name (host)"}" value="${esc(b.name)}"><select aria-label="Pace" data-speed="${i}">${[
         [0.8, "New"],
         [1, "Regular"],
         [1.2, "Expert"],
       ]
         .map(
           ([s, t]) =>
             `<option value="${s}" ${s === b.speed ? "selected" : ""}>${t}</option>`,
         )
         .join("")}</select></div>`,
   )
   .join("")}
 <h3 class=section>Plan preference</h3><div class=choices>${["balanced", "speed"].map((mode) => btn(mode, mode === "speed" ? "Speed" : "Balanced", a.mode === mode ? "selected" : "")).join("")}</div><p class=sub>${a.mode === "speed" ? "Shortest predicted finish." : "Share the work and limit handoffs."}</p>
 <label class=check><input type=checkbox id=started ${a.started ? "checked" : ""}>Already started?</label>
 ${
   a.started
     ? `<p class=sub>Mark through a local step, including every attached assembly. These are LDraw steps, not booklet numbers.</p><div class=row><select id=through>${Object.keys(
         tasks,
       )
         .map((k) => `<option value="${k}">${taskTitle(k)}</option>`)
         .join(
           "",
         )}</select>${btn("mark", "Mark", "outline")}</div>${a.through.map((k) => btn("unmark", taskTitle(k) + icon("x"), "ghost", k)).join("")}`
     : ""
 }
 ${btn("create", "Create room " + icon("arrow-right"), "primary wide")}${btn("upload", "Use another model", "ghost wide", meta.set.id)}</section>`;
  main
    .querySelectorAll("[data-name]")
    .forEach(
      (el) => (el.oninput = () => (a.team[el.dataset.name].name = el.value)),
    );
  main
    .querySelectorAll("[data-speed]")
    .forEach(
      (el) =>
        (el.onchange = () => (a.team[el.dataset.speed].speed = +el.value)),
    );
  $("started").onchange = (e) => {
    a.started = e.target.checked;
    config();
  };
  paint();
}
async function create() {
  const body = {
    model: meta.id,
    mode: setup.mode,
    team: setup.team.map((b, i) => ({
      ...b,
      name: b.name.trim() || "Builder " + (i + 1),
    })),
    through: setup.started ? setup.through : [],
  };
  loading("Planning your build…");
  try {
    enter(await api("rooms", body), true);
  } catch (e) {
    config();
    err(e);
  }
}
function enter(auth, host = false) {
  localStorage["room" + auth.code] = auth.token;
  localStorage.last = auth.code;
  joining = host;
  sheet.close();
  location.hash = "room/" + auth.code;
}
function join() {
  dialog(
    "Join a room",
    `<form id=joinform><p>Enter the six digits on the host’s screen.</p>${input("roomcode", 'inputmode=numeric pattern="[0-9]{6}" maxlength=6 placeholder="000000" required')}<button class="primary wide">Find room</button></form>`,
  );
  $("joinform").onsubmit = (e) => {
    e.preventDefault();
    const c = $("roomcode").value;
    sheet.close();
    if (location.hash === "#join/" + c) route();
    else location.hash = "join/" + c;
  };
  $("roomcode").focus();
}
async function lobby(c) {
  if (localStorage["room" + c]) {
    location.hash = "room/" + c;
    return;
  }
  const l = await api("rooms/" + c);
  main.innerHTML = `<section class=narrow>${back()}<h1>Who are you?</h1><p>${esc(l.name)} · Room ${c}</p>${l.seats.map((s, i) => `<button class="item seat" data-do="seat" data-vl="${i}" ${s.open ? "" : "disabled"}>${badge(i, s.name)}${esc(s.name)}${s.open ? icon("arrow-right") : "Taken"}</button>`).join("")}<p class=sub>Lost your seat? Ask the host to reset your connection.</p></section>`;
  paint();
}
async function invite() {
  const data = await api("invite/" + code);
  dialog(
    "Invite your crew",
    `<div class=invite><img src="${data.qr}" alt="Join room QR code"><h1>${code}</h1><p>Scan on the same Wi-Fi, or enter this code on the host’s site.</p><input readonly id=link value="${esc(data.link)}">${btn("share", icon("share-2") + " Share link", "primary wide")}</div>`,
  );
}
function connect(epoch) {
  const socket = (ws = new WebSocket(
    (location.protocol === "https:" ? "wss://" : "ws://") +
      location.host +
      "/live/" +
      code,
  ));
  socket.onopen = () => socket.send(token);
  socket.onmessage = async (e) => {
    if (epoch !== flow || socket !== ws) return;
    const state = JSON.parse(e.data);
    const first = !room;
    if (first || !tasks || meta?.id !== state.model) {
      try {
        const [m, t] = await Promise.all(
          ["info", "tasks"].map((x) =>
            api("model/" + state.model + "/" + x + ".json"),
          ),
        );
        if (epoch !== flow || socket !== ws) return;
        meta = m;
        tasks = t;
      } catch {
        socket.close();
        return;
      }
    }
    if (room && room.rev > state.rev) return;
    const before = room;
    room = state;
    online = true;
    if (first) {
      header(true);
      tab = joining ? "team" : "build";
      joining = false;
    }
    if (before && before.history.length < state.history.length) {
      const last = state.history.at(-1);
      if (
        state.done[last] !== state.me &&
        Object.keys(state.jobs).some(
          (k) => state.jobs[k] === state.me && tasks[k].deps.includes(last),
        )
      )
        notify(
          state.team[state.done[last]].name + " finished " + last + " for you",
        );
    }
    render();
  };
  socket.onclose = (e) => {
    if (epoch !== flow) return;
    online = false;
    if (e.code === 4003) {
      localStorage.removeItem("room" + code);
      location.hash = "join/" + code;
      return;
    }
    if (room) render();
    else loading("Reconnecting to your room…");
    setTimeout(() => {
      if (epoch === flow) connect(epoch);
    }, 1200);
  };
}
const me = () => room.team[room.me];
const work = (i) => Object.keys(room.jobs).filter((k) => room.jobs[k] === i);
const next = (i) =>
  room.team[i].current || room.ready.find((k) => room.jobs[k] === i);
const person = (i) =>
  i === -1 ? "the completed tray" : room.team[i]?.name || "another builder";
const identify = (k) =>
  Object.hasOwn(room.done, k) ? room.done[k] : room.jobs[k];
const assigned = (k) =>
  Object.keys(room.jobs).filter((q) => tasks[q].deps.includes(k));
function moves(k) {
  const t = tasks[k];
  const needed = t.deps.filter(
    (d) => identify(d) !== room.me || t.join.includes(d),
  );
  const outgoing = assigned(k).filter((q) => room.jobs[q] !== room.me);
  return (
    needed
      .map(
        (d) =>
          `<div class=handoff>${icon("hand")}<span>${identify(d) === room.me ? "Use" : Object.hasOwn(room.done, d) ? "Collect" : "Wait for"} <b>${taskTitle(d)}</b>${identify(d) !== room.me ? " from " + esc(person(identify(d))) : ""}. ${t.join.includes(d) ? "Attach in the highlighted position. Check fit before pressing." : "Continue on the same assembly."}</span></div>`,
      )
      .join("") +
    outgoing
      .map(
        (q) =>
          `<div class=handoff>${icon("arrow-right")}<span>After this step, pass <b>${t.a}</b> to ${esc(person(room.jobs[q]))} for ${q}.</span></div>`,
      )
      .join("")
  );
}
function parts(k, interactive = false) {
  return tasks[k].parts
    .map(
      (p, i) =>
        `<div class="row partrow">${interactive ? `<input aria-label="Collected ${esc(p.name)}" type=checkbox data-check="${i}" ${room.checks[k]?.includes(i) ? "checked" : ""}>` : ""}<button class="part ${part === i && k === current() ? "picked" : ""}" data-do="isolate" data-vl="${k}|${i}"><span class=chip style="background:${p.hex}"></span><b>${p.qty}×</b><div>${esc(p.name)}<small>${esc(p.color)} · ${esc(p.id.replace(".dat", ""))}</small></div>${icon("focus")}</button></div>`,
    )
    .join("");
}
const current = () => inspect || next(room.me);
function viewport() {
  return `<section id=viewport><div class=loading>Loading bricks…</div><div class=viewbuttons><button data-v=shade>Faded</button><button data-v=new>New</button><button data-v=all>Fit all</button><button data-v=freeze>Freeze</button></div></section>`;
}
function build() {
  const i = room.me,
    k = current();
  if (!k) {
    const pending = work(i)[0],
      wait = pending
        ? tasks[pending].deps.filter((d) => !(d in room.done))
        : [];
    return `<section class="card waiting">${icon("clock-3")}<h2>${!me().active ? "You’re on a break" : !Object.keys(room.jobs).length ? "Build complete!" : pending ? "Waiting for a part of the build" : "Your queue is clear"}</h2><p>${wait.map((d) => esc(person(identify(d))) + " needs to finish " + taskTitle(d) + ".").join("<br>") || "Check the crew tab for progress."}</p>${btn("team", "See crew", "outline")}</section>`;
  }
  const t = tasks[k],
    active = me().current === k,
    preview = !!inspect,
    locked = !online || room.paused;
  const order = Object.keys(tasks).filter((id) => tasks[id].a === t.a),
    pos = order.indexOf(k);
  const nav = (d, title) =>
    `<button class="ghost round" data-do="preview" data-vl="${order[pos + d]}" ${order[pos + d] ? "" : "disabled"} aria-label="${title}">${icon(d < 0 ? "chevron-left" : "chevron-right")}</button>`;
  const done = k in room.done;
  return `<div class=buildgrid><section class=scene>
 <div class="row between stephead">${nav(-1, "Previous step")}<div><small>${t.a} · Step ${t.step} / ${tasks[order.at(-1)].step}</small><h2>${esc(t.name)}</h2></div>${nav(1, "Next step")}</div>
 ${viewport()}<div class="row between caption"><small>${part != null ? "Isolating one piece type" : "New pieces in color"} · Drag to rotate</small>${part != null ? btn("clear", "Show all", "ghost") : ""}</div></section>
 <section class=tray>${preview ? `<div class=notice>${done ? "Completed" : "Preview"} · ${esc(person(identify(k)))} ${btn("build", "Back to my work", "ghost")}</div>` : ""}
 ${moves(k)}
 <div class="row between"><h3>${t.parts.length ? "Gather pieces" : "Combine assemblies"}</h3><small>${t.parts.reduce((s, p) => s + p.qty, 0)} picks</small></div>${parts(k, active && !preview && !locked)}
 ${t.join.map((d) => btn("preview", icon("box") + taskTitle(d), "outline wide", d)).join("")}
 <p class=sub>${t.parts.length ? "Tap a piece to locate it. Bag numbers unavailable." : ""}</p>
 ${preview ? "" : `<div class=bottom><button class="primary wide" data-do="${active ? "finish" : "start"}" data-vl="${k}" ${locked ? "disabled" : ""}>${icon(active ? "check" : "play")}${active ? "Complete step" : "Start step"}</button>${active ? btn("release", "Release unfinished step", "ghost wide", k) : ""}</div>`}</section></div>`;
}
function inventory() {
  const mine = work(room.me),
    totals = new Map();
  for (const k of mine)
    for (const p of tasks[k].parts) {
      const key = p.id + "|" + p.code;
      if (!totals.has(key)) totals.set(key, { ...p, qty: 0 });
      totals.get(key).qty += p.qty;
    }
  return `<section class=narrow><h2>My pieces</h2><p>Collect one step at a time. No verified bag mapping.</p><details class=card><summary>All remaining picks · ${[...totals.values()].reduce((n, p) => n + p.qty, 0)}</summary>${[...totals.values()].map((p) => `<p class=row><span class=chip style="background:${p.hex}"></span>${p.qty}× ${esc(p.color + " " + p.name)} · ${esc(p.id)}</p>`).join("")}</details><h3 class=section>Upcoming steps</h3>${mine.map((k) => `<details class=card data-key="${k}"><summary>${taskTitle(k)} · ${room.ready.includes(k) ? "Ready" : "Queued"}</summary>${parts(k)}${btn("preview", "View step", "outline wide", k)}</details>`).join("")}</section>`;
}
function dashboard() {
  const host = room.me === 0;
  const remaining = Object.keys(room.jobs),
    total = Object.keys(tasks).length;
  const completed = new Set(Object.keys(tasks).map((k) => tasks[k].a)),
    left = new Set(remaining.map((k) => tasks[k].a));
  const transfers = remaining.flatMap((k) =>
    tasks[k].deps
      .filter((d) => identify(d) !== room.jobs[k])
      .map((d) => [d, k]),
  );
  const delay = remaining.filter((k) => !room.ready.includes(k));
  const summary = room.team
    .map((b, i) => {
      const k = next(i),
        mine = work(i);
      return `<div class=card><div class=row>${badge(i, b.name)}<div class=grow><b>${esc(b.name)}${i === room.me ? " (you)" : ""}</b><small>${!b.active ? "Away" : b.online ? "Online" : b.joined ? "Disconnected" : "Not joined"} · ${mine.length} steps left</small></div></div>
 <p>${k ? btn("preview", (b.current ? "Building " : "Next · ") + taskTitle(k), "ghost", k) : "No ready step"}</p>
 ${host ? btn("active", b.active ? "Take break" : "Return", "outline", i) + (i && b.joined ? btn("reset", "Reset seat", "ghost", i) : "") : ""}</div>`;
    })
    .join("");
  return `<section class=team><small>${esc(meta.set.name)} · #${meta.set.id}</small><div class="row between"><h2>Crew overview</h2>${btn("invite", icon("users") + "Invite", "primary")}</div>
 <div class="card metrics"><div><small>Predicted left</small><h2>${remaining.length ? fmt(room.left) : "Done"}</h2></div><div><small>Saved vs solo¹</small><h2>${room.base > room.estimate ? fmt(room.base - room.estimate) : "—"}</h2></div><div><small>Assemblies</small><h2>${completed.size - left.size}/${completed.size}</h2></div></div>
 <small>¹ Predicted at last plan · ${room.mode} · ${total - remaining.length} of ${total} steps done</small>
 <div class=crew>${summary}</div>
 ${host ? `<div class=actions>${btn("pause", room.paused ? "Resume" : "Pause", "outline")}${btn("plus", icon("plus") + "Builder", "outline")}${btn("replan", icon("refresh-cw") + "Rebalance", "outline")}</div><p class=sub>Reset a disconnected seat to let someone rejoin with the same work. Take a break to redistribute unstarted steps.</p>` : ""}
 <details class=card data-key=moves><summary>Upcoming handoffs · ${transfers.length}</summary>${transfers.map(([d, k]) => btn("preview", esc(person(identify(d))) + " · " + d + " → " + esc(person(room.jobs[k])) + " · " + k, "ghost wide", k)).join("")}</details>
 <details class=card data-key=wait><summary>Waiting for prerequisites · ${delay.length}</summary>${delay.map((k) => btn("preview", k + " needs " + tasks[k].deps.filter((d) => !(d in room.done)).join(", "), "ghost wide", k)).join("")}</details>
 <details class=card data-key=assembly><summary>Assembly list</summary>${[
   ...completed,
 ]
   .map((a) => {
     const k =
       remaining.find((k) => tasks[k].a === a) ||
       Object.keys(tasks).findLast((k) => tasks[k].a === a);
     return btn(
       "preview",
       (left.has(a) ? "Remaining · " : "Complete · ") + taskTitle(k),
       "ghost wide",
       k,
     );
   })
   .join("")}</details>
 ${meta.warnings.map((s) => "<p class=warning>" + esc(s) + "</p>").join("")}${attribution()}</section>`;
}
function render() {
  if (!room) return;
  const key =
    tab === "build" && current() ? room.model + current() + "|" + part : null;
  const old = key && key === viewerKey ? $("viewport") : null;
  const opened = [...main.querySelectorAll("details[open]")].map(
    (d) => d.dataset.key,
  );
  const percent = (100 * Object.keys(room.done).length) / meta.steps;
  const mine = Object.values(room.done).filter((i) => i === room.me).length;
  main.innerHTML = `<section class=live><div class="row between livehead"><div class=row>${badge(room.me, me().name)}<div><strong class=person>${esc(me().name)}</strong><small>${mine} steps done</small></div></div><div class=overall><small>${Object.keys(room.done).length} / ${meta.steps} total</small><progress value="${percent}" max=100></progress></div></div>
 <nav>${[
   ["build", "box", "Build"],
   ["inventory", "boxes", "Pieces"],
   ["team", "users", "Crew"],
 ]
   .map(([t, ic, label]) => btn(t, icon(ic) + label, t === tab ? "on" : ""))
   .join("")}</nav>
 ${!online || room.paused ? "<div class=warning>" + (!online ? "Reconnecting… Changes are locked." : "Paused by host") + "</div>" : ""}
 ${tab === "build" ? build() : tab === "team" ? dashboard() : inventory()}</section>`;
  if (old && $("viewport")) $("viewport").replaceWith(old);
  else if (key && $("viewport"))
    view($("viewport"), room.model, current(), tasks[current()].parts[part]);
  else closeViewer();
  viewerKey = key;
  main.querySelectorAll("details").forEach((d) => {
    if (d.dataset.key && opened.includes(d.dataset.key)) d.open = true;
  });
  paint();
}
async function mutate(op, extra = {}) {
  if (!online) throw Error("Wait for reconnection.");
  const r = room;
  await api("rooms/" + code, { op, ...extra }, token);
  if (op === "finish") {
    part = null;
    const q = Object.keys(r.jobs).find(
      (k) => tasks[k].deps.includes(extra.task) && r.jobs[k] !== r.me,
    );
    notify(
      q
        ? "Pass " + tasks[extra.task].a + " to " + person(r.jobs[q])
        : "Step complete",
    );
  }
}
document.onchange = (e) => {
  if (e.target.matches("[data-check]"))
    mutate("check", {
      task: current(),
      index: +e.target.dataset.check,
      checked: e.target.checked,
    }).catch((e) => {
      err(e);
      render();
    });
};
document.onclick = async (e) => {
  const b = e.target.closest("[data-do]");
  if (!b || b.disabled) return;
  const a = b.dataset.do,
    v = b.dataset.vl;
  b.disabled = true;
  try {
    switch (a) {
      case "theme":
        theme = theme === "dark" ? "light" : "dark";
        localStorage.theme = theme;
        header(!!room);
        break;
      case "home":
        if (location.hash) location.hash = "";
        else {
          flow++;
          home();
        }
        break;
      case "close":
        sheet.close();
        break;
      case "join":
        join();
        break;
      case "camera":
        await camera();
        break;
      case "snap":
        snap();
        break;
      case "photo":
        sheet.close();
        pick("image/*", recognize);
        break;
      case "set":
        confirmSet((await api("search?q=" + v)).find((s) => s.id === v));
        break;
      case "resolve":
        await resolve(v);
        break;
      case "upload":
        pick(".ldr,.mpd", (f) => resolve(v, f));
        break;
      case "add":
        if (setup.team.length < 12) setup.team.push({ name: "", speed: 1 });
        config();
        break;
      case "remove":
        if (setup.team.length > 1) setup.team.pop();
        config();
        break;
      case "speed":
      case "balanced":
        setup.mode = a;
        config();
        break;
      case "mark":
        setup.through = [...new Set([...setup.through, $("through").value])];
        config();
        break;
      case "unmark":
        setup.through = setup.through.filter((k) => k !== v);
        config();
        break;
      case "create":
        await create();
        break;
      case "seat":
        enter(await api("rooms/" + code, { op: "join", index: +v }));
        break;
      case "resume":
        location.hash = "room/" + v;
        break;
      case "invite":
        await invite();
        break;
      case "share": {
        const url = $("link").value;
        if (navigator.share)
          await navigator.share({ url, title: "Join BrickSplit" });
        else if (navigator.clipboard) {
          await navigator.clipboard.writeText(url);
          notify("Link copied");
        } else {
          $("link").select();
          document.execCommand("copy");
          notify("Link selected");
        }
        break;
      }
      case "team":
      case "inventory":
      case "build":
        tab = a;
        inspect = part = null;
        render();
        scrollTo(0, 0);
        break;
      case "preview":
        inspect = v === next(room.me) ? null : v;
        tab = "build";
        part = null;
        render();
        scrollTo(0, 0);
        break;
      case "isolate": {
        const [k, i] = v.split("|");
        part = current() === k && part === +i ? null : +i;
        tab = "build";
        inspect = k === next(room.me) ? null : k;
        render();
        scrollTo(0, 0);
        break;
      }
      case "clear":
        part = null;
        render();
        break;
      case "start":
      case "finish":
      case "release":
        if (
          a === "release" &&
          !confirm("Return collected pieces to the tray and release this step?")
        )
          break;
        await mutate(a, { task: v });
        if (a === "finish") scrollTo(0, 0);
        break;
      case "pause":
        await mutate(a, { checked: !room.paused });
        break;
      case "replan":
        await mutate(a);
        notify("Unstarted tasks rebalanced");
        break;
      case "reset":
        if (
          confirm(
            "Disconnect this seat? The current task will remain reserved for the replacement.",
          )
        )
          await mutate(a, { index: +v });
        break;
      case "active":
        await mutate(a, { index: +v, checked: !room.team[+v].active });
        break;
      case "plus":
        dialog(
          "Add a builder",
          input("newname", 'placeholder="Name" maxlength=24') +
            btn("addseat", "Add and rebalance", "primary wide"),
        );
        break;
      case "addseat":
        await mutate("add", { name: $("newname").value });
        sheet.close();
        break;
    }
  } catch (e) {
    if (e.name !== "AbortError") err(e);
  } finally {
    b.disabled = false;
  }
};
async function route() {
  const epoch = ++flow;
  ws?.close();
  sheet.close();
  stop();
  closeViewer();
  viewerKey = null;
  room = null;
  tasks = null;
  inspect = part = null;
  header();
  const [, action, c] = location.hash.match(/^#(room|join)\/(\d{6})$/) || [];
  code = c;
  token = localStorage["room" + code];
  scrollTo(0, 0);
  if (!code) return home();
  loading("Opening your room…");
  if (action === "room" && token) {
    connect(epoch);
    return;
  }
  try {
    await lobby(code);
  } catch (e) {
    location.hash = "";
    err(e);
  }
}
window.onhashchange = route;
window.addEventListener("offline", () => {
  if (room) {
    online = false;
    ws.close();
    render();
  }
});
window.addEventListener("online", () => {
  if (room && !online) route();
});
if ("serviceWorker" in navigator)
  navigator.serviceWorker.register("/sw.js").catch(() => {});

route();
