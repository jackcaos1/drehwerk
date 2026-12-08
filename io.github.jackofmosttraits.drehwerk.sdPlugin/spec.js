// Shared building blocks of the Drehwerk inspectors: an editor for one "spec" (what a dial does when
// turned or pressed) and an editor for a list of such specs. A spec is a plain object like
// {kind: "volume", source: "sink", device: "", step: 4}; see Dials in drehwerk.py for what runs it.
const Spec = (() => {
  const lists = { sink: [], source: [], apps: [] };
  const editors = new Set();
  const itemEditors = new Set();
  let uid = 0;

  function h(tag, props = {}, ...kids) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(props)) {
      if (key.startsWith("on")) node[key] = value;
      else node.setAttribute(key, value);
    }
    node.append(...kids);
    return node;
  }
  const field = (label, control) => h("div", { class: "sdpi-item" }, h("div", { class: "sdpi-item-label" }, label), control);
  function select(options) {
    const node = h("select", { class: "sdpi-item-value" });
    for (const [value, text] of options) node.append(new Option(text, value));
    return node;
  }
  const input = (type, props = {}) => h("input", { class: "sdpi-item-value", type, ...props });

  const KINDS = {
    rotate: [["none", "Nothing"], ["volume", "Volume"], ["scroll", "Scroll wheel"]],
    press: [["none", "Nothing"], ["mute", "Mute"], ["click", "Mouse click"], ["device", "Set default device"], ["command", "Run command"]],
  };

  class SpecEditor {
    constructor(mode, onChange) {
      this.onChange = onChange;
      this.device = "";
      const id = `apps${uid++}`;
      this.kind = select(KINDS[mode]);
      this.source = select([["sink", "Output"], ["source", "Input"], ["app", "Application"]]);
      this.deviceSelect = select([]);
      this.app = input("text", { list: id, placeholder: "e.g. spotify" });
      this.datalist = h("datalist", { id });
      this.step = input("number", { min: 1, max: 20, value: 4 });
      this.axis = select([["vertical", "Vertical"], ["horizontal", "Horizontal"]]);
      this.lines = input("number", { min: 1, max: 20, value: 1 });
      this.invert = h("input", { type: "checkbox" });
      this.button = select([["left", "Left"], ["middle", "Middle"], ["right", "Right"]]);
      this.command = input("text", { placeholder: "shell command" });
      // [row, kinds it belongs to]
      this.rows = [
        [field("Source", this.source), ["volume", "mute", "device"]],
        [field("Device", this.deviceSelect), ["volume", "mute", "device"], "device"],
        [field("App", h("span", { style: "display:contents" }, this.app, this.datalist)), ["volume", "mute"], "app"],
        [field("Step (%)", this.step), ["volume"]],
        [field("Direction", this.axis), ["scroll"]],
        [field("Lines per click", this.lines), ["scroll"]],
        [field("Invert", this.invert), ["scroll"]],
        [field("Button", this.button), ["click"]],
        [field("Command", this.command), ["command"]],
      ];
      this.root = h("div", {}, field("Action", this.kind), ...this.rows.map((r) => r[0]));
      this.kind.onchange = () => this.edited(this.kind);
      for (const control of [this.source, this.deviceSelect, this.app, this.step, this.axis, this.lines, this.invert, this.button, this.command])
        control.onchange = () => this.edited(control);
      editors.add(this);
      this.fill();
    }

    edited(control) {
      if (control === this.source || control === this.kind) this.device = "";
      else if (control === this.deviceSelect) this.device = this.deviceSelect.value;
      this.fill();
      this.onChange();
    }

    fill() {
      const kind = this.kind.value;
      // "Set default device" cannot target an app
      const app = this.source.querySelector("option[value=app]");
      app.disabled = app.hidden = kind === "device";
      if (kind === "device" && this.source.value === "app") this.source.value = "sink";
      const items = lists[this.source.value] || [];
      const first = kind === "device" ? "Choose..." : "Default";
      const options = [new Option(first, "")].concat(items.map((d) => new Option(d.description, d.name)));
      // keep a saved device selectable even while it is unplugged
      if (this.device && !items.some((d) => d.name === this.device)) options.push(new Option(`${this.device} (not found)`, this.device));
      this.deviceSelect.replaceChildren(...options);
      this.deviceSelect.value = this.device;
      this.datalist.replaceChildren(...lists.apps.map((name) => new Option(name)));
      const isApp = this.source.value === "app";
      for (const [row, kinds, only] of this.rows) {
        let show = kinds.includes(kind);
        if (only === "device") show = show && !isApp;
        if (only === "app") show = show && isApp;
        row.style.display = show ? "flex" : "none";
      }
    }

    get() {
      const kind = this.kind.value;
      const target = { source: this.source.value, device: this.device, app: this.app.value.trim() };
      switch (kind) {
        case "volume": return { kind, ...target, step: Number(this.step.value) || 4 };
        case "mute": return { kind, ...target };
        case "device": return { kind, source: target.source, device: this.device };
        case "scroll": return { kind, axis: this.axis.value, step: Number(this.lines.value) || 1, invert: this.invert.checked };
        case "click": return { kind, button: this.button.value };
        case "command": return { kind, command: this.command.value };
        default: return { kind: "none" };
      }
    }

    set(spec) {
      spec = spec || {};
      this.kind.value = spec.kind || "none";
      this.source.value = spec.source || "sink";
      this.device = spec.device || "";
      this.app.value = spec.app || "";
      this.step.value = spec.kind === "volume" && spec.step ? spec.step : 4;
      this.axis.value = spec.axis || "vertical";
      this.lines.value = spec.kind === "scroll" && spec.step ? spec.step : 1;
      this.invert.checked = !!spec.invert;
      this.button.value = spec.button || "left";
      this.command.value = spec.command || "";
      this.fill();
    }
  }

  // A list of {label, <mode>: spec}; one item is edited at a time.
  class ItemsEditor {
    constructor(mode, noun, max, onChange) {
      this.mode = mode; this.noun = noun; this.max = max; this.onChange = onChange;
      itemEditors.add(this);
      this.items = [{ label: "" }];
      this.index = 0;
      this.picker = select([]);
      this.add = h("button", { type: "button" }, "Add");
      this.remove = h("button", { type: "button" }, "Remove");
      this.label = input("text", { placeholder: "shown on the dial" });
      this.spec = new SpecEditor(mode, () => this.edited());
      this.root = h("div", {}, field(noun, this.picker), h("div", { class: "sdpi-buttons" }, this.add, this.remove),
        field("Label", this.label), this.spec.root);
      this.picker.onchange = () => { this.index = Number(this.picker.value); this.load(); };
      this.label.onchange = () => this.edited();
      this.add.onclick = () => {
        this.items.push({ label: "" });
        this.index = this.items.length - 1;
        this.load();
        this.onChange();
      };
      this.remove.onclick = () => {
        this.items.splice(this.index, 1);
        if (!this.items.length) this.items.push({ label: "" });
        this.index = Math.min(this.index, this.items.length - 1);
        this.load();
        this.onChange();
      };
    }

    edited() {
      this.items[this.index] = { label: this.label.value.trim(), [this.mode]: this.spec.get() };
      this.refreshPicker();
      this.onChange();
    }

    refreshPicker() {
      this.picker.replaceChildren(...this.items.map((item, i) => new Option(`${i + 1}${item.label ? ": " + item.label : ""}`, i)));
      this.picker.value = this.index;
      this.add.disabled = this.items.length >= this.max;
      this.remove.disabled = this.items.length <= 1;
    }

    load() {
      const item = this.items[this.index];
      this.label.value = item.label || "";
      this.spec.set(item[this.mode]);
      this.refreshPicker();
    }

    get() { return this.items; }

    setMax(max) {
      this.max = max;
      this.refreshPicker();
    }

    set(items) {
      this.items = Array.isArray(items) && items.length ? items.slice() : [{ label: "" }];
      this.index = 0;
      this.load();
    }
  }

  // Brightness and colours of the dial's LED ring, stored as settings.ring. Defaults match the firmware.
  const BAR = ["low", "mid", "high", "muted"];
  const SELECTION = ["selected", "other"];
  const COLORS = {
    low: ["Low", "#00ff00"], mid: ["Middle", "#ffbf00"], high: ["High", "#ff0000"], muted: ["Muted", "#ff0000"],
    selected: ["Selected item", "#5aa0ff"], other: ["Other items", "#000019"],
  };

  class RingEditor {
    constructor(keys, onChange) {
      this.brightness = input("range", { min: 0, max: 100, step: 5, value: 100 });
      this.meter = keys.includes("low") ? h("input", { type: "checkbox" }) : null;
      this.colors = keys.map((key) => [key, h("input", { type: "color", value: COLORS[key][1] })]);
      const reset = h("button", { type: "button" }, "Reset");
      reset.onclick = () => { this.set({ meter: this.meter?.checked }); onChange(); };
      for (const control of [this.brightness, this.meter, ...this.colors.map((c) => c[1])]) if (control) control.onchange = onChange;
      this.root = h("div", {}, h("div", { class: "sdpi-heading" }, "LED ring"), field("Brightness", this.brightness),
        ...(this.meter ? [field("Live level", this.meter)] : []),
        ...this.colors.map(([key, control]) => field(COLORS[key][0], control)), h("div", { class: "sdpi-buttons" }, reset));
    }

    get() {
      return { brightness: Number(this.brightness.value), ...(this.meter && { meter: this.meter.checked }), ...Object.fromEntries(this.colors.map(([key, c]) => [key, c.value])) };
    }

    set(ring) {
      ring = ring || {};
      this.brightness.value = ring.brightness ?? 100;
      if (this.meter) this.meter.checked = !!ring.meter;
      for (const [key, control] of this.colors) control.value = ring[key] || COLORS[key][1];
    }
  }

  // Opens the socket of a property inspector. init(settings, api) builds the page; api.save(settings) stores it.
  function connect(port, uuid, registerEvent, actionInfo, init, ringKeys = BAR) {
    const parsed = JSON.parse(actionInfo);
    const socket = new WebSocket(`ws://127.0.0.1:${port}`);
    let current = parsed.payload.settings || {};
    const store = (settings) => {
      current = { ...settings, ring: ring.get() };
      socket.send(JSON.stringify({ event: "setSettings", context: uuid, payload: current }));
    };
    const ring = new RingEditor(ringKeys, () => store(current));
    init(current, { save: store });
    ring.set(current.ring);
    document.body.append(ring.root);
    socket.onopen = () => {
      socket.send(JSON.stringify({ event: registerEvent, uuid }));
      socket.send(JSON.stringify({ event: "sendToPlugin", action: parsed.action, context: uuid, payload: {} }));
    };
    socket.onmessage = (e) => {
      const msg = JSON.parse(e.data);
      if (msg.event !== "sendToPropertyInspector" || !msg.payload.apps) return;
      lists.apps = msg.payload.apps;
      lists.sink = msg.payload.sink || [];
      lists.source = msg.payload.source || [];
      editors.forEach((editor) => editor.fill());
      if (msg.payload.max_items) itemEditors.forEach((list) => list.setMax(msg.payload.max_items));
    };
  }

  return { h, field, input, SpecEditor, ItemsEditor, RingEditor, BAR, SELECTION, connect };
})();
