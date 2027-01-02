// Battery Brief — page des piles (brique du Hub SDR).
// Composant web sans dépendance ni étape de build. Le DOM est construit
// élément par élément (h()) : les données passent par des nœuds texte, jamais
// par du HTML assemblé. Aucun rechargement de page : le socle hub_sdr s'en charge.

const I18N = {
  fr: {
    title: "Battery Brief",
    refresh: "Actualiser",
    loading: "Recherche des piles…",
    error: "Lecture impossible",
    sections: { batteries: "Piles", alerts: "Alertes", history: "Historique" },
    none: "Aucune pile trouvée. Battery Brief suit les entités de classe « batterie » (niveau en % ou pile basse).",
    excluded_title: "Piles exclues ({count})",
    excluded_hint: "Rechargeables (téléphones, appareils qui se rechargent), doublons (capteur « pile basse » d'un appareil qui donne déjà son niveau) exclus d'office, ou exclus par toi.",
    low: "Pile basse",
    unavailable: "Ne répond plus depuis {hours} h",
    silent: "Muet depuis {hours} h",
    binary_ok: "Pile correcte",
    binary_low: "Pile basse",
    no_level: "Pas encore de niveau",
    threshold: "Seuil",
    threshold_default: "par défaut ({value} %)",
    threshold_own: "Seuil de l'appareil",
    threshold_hint: "Entre {min} et {max} %. Vide : seuil par défaut.",
    threshold_locked: "Dérogation confirmée le {date} : seuil bloqué à {value} % jusqu'au prochain changement de pile.",
    biased: "Relève peu fiable : s'éteint vers {level} %",
    suspect_maker: "La pile baisse bien plus vite que l'autonomie annoncée : appareil défaillant ou mal réglé ?",
    suspect_peers: "La pile baisse bien plus vite que sur les appareils identiques : appareil défaillant ou mal réglé ?",
    suspect_fast: "La pile a perdu {points} points en {duration} : appareil défaillant ?",
    suspect_fast_plain: "La pile baisse de plus de 10 % par jour : appareil défaillant ?",
    hours: "{value} h",
    days: "{value} j",
    excluded: "Exclure de Battery Brief",
    autonomy: "Autonomie annoncée par le fabricant (mois)",
    autonomy_hint: "Facultatif : sert à repérer une pile qui fond.",
    save: "Enregistrer",
    cycle: "Pile en place depuis {days} j",
    cycle_partial: " (pile pas forcément neuve au départ)",
    rate: "Baisse : {rate} % par jour",
    rate_none: "Baisse : pas encore assez de mesures",
    days_left: "Seuil atteint dans {days} j environ",
    questions_title: "Questions en attente",
    q_new: "Battery Brief a trouvé {count} pile(s). Coche celles qui sont neuves : leur durée de vie sera mesurée dès aujourd'hui.",
    q_new_submit: "Valider",
    q_replaced: "{name} : le niveau est remonté de {before} à {after} %. Pile remplacée ?",
    q_replaced_binary: "{name} : la pile n'est plus signalée basse. Pile remplacée ?",
    q_derogation: "{name} s'est éteint vers {extinction} % : alerter à {threshold} %, au-dessus de la plage normale ?",
    answers: {
      yes: "Oui",
      no: "Non",
      keep: "Oui, garder le seuil dérogé",
      range: "Oui, revenir à 30 %",
      confirm: "Confirmer",
      refuse: "Refuser (30 %)",
    },
    alerts_none: "Aucune alerte.",
    alerts_low: "Piles basses",
    alerts_unavailable: "Appareils muets",
    alerts_biased: "Relèves peu fiables",
    alerts_suspect: "Appareils à surveiller",
    history_none: "Aucun changement de pile enregistré pour l'instant.",
    history_cycle: "{start} → {end} : {days} j",
    history_partial: " (cycle partiel)",
    current: "Pile actuelle : {days} j",
    percent: "{value} %",
  },
  en: {
    title: "Battery Brief",
    refresh: "Refresh",
    loading: "Looking for batteries…",
    error: "Couldn't read batteries",
    sections: { batteries: "Batteries", alerts: "Alerts", history: "History" },
    none: "No battery found. Battery Brief follows entities of the “battery” class (level in % or battery low).",
    excluded_title: "Excluded batteries ({count})",
    excluded_hint: "Rechargeables (phones, devices that charge) and duplicates (“battery low” sensor of a device that already reports its level) are excluded automatically, or excluded by you.",
    low: "Battery low",
    unavailable: "Not responding for {hours} h",
    silent: "Silent for {hours} h",
    binary_ok: "Battery fine",
    binary_low: "Battery low",
    no_level: "No level yet",
    threshold: "Threshold",
    threshold_default: "default ({value}%)",
    threshold_own: "Device threshold",
    threshold_hint: "Between {min} and {max}%. Empty: default threshold.",
    threshold_locked: "Derogation confirmed on {date}: threshold locked at {value}% until the next battery change.",
    biased: "Unreliable reading: shuts down around {level}%",
    suspect_maker: "The battery drains much faster than the announced lifetime: faulty or badly set device?",
    suspect_peers: "The battery drains much faster than on identical devices: faulty or badly set device?",
    suspect_fast: "The battery lost {points} points in {duration}: faulty device?",
    suspect_fast_plain: "The battery drops by more than 10% a day: faulty device?",
    hours: "{value} h",
    days: "{value} d",
    excluded: "Exclude from Battery Brief",
    autonomy: "Lifetime announced by the maker (months)",
    autonomy_hint: "Optional: helps spot a battery that drains too fast.",
    save: "Save",
    cycle: "Battery in place for {days} d",
    cycle_partial: " (not necessarily new at the start)",
    rate: "Drain: {rate}% per day",
    rate_none: "Drain: not enough readings yet",
    days_left: "Threshold reached in about {days} d",
    questions_title: "Pending questions",
    q_new: "Battery Brief found {count} battery(ies). Tick the new ones: their lifetime is measured from today.",
    q_new_submit: "Confirm",
    q_replaced: "{name}: the level went up from {before} to {after}%. Battery replaced?",
    q_replaced_binary: "{name}: the battery is no longer reported low. Battery replaced?",
    q_derogation: "{name} shut down around {extinction}%: alert at {threshold}%, above the normal range?",
    answers: {
      yes: "Yes",
      no: "No",
      keep: "Yes, keep the derogated threshold",
      range: "Yes, go back to 30%",
      confirm: "Confirm",
      refuse: "Refuse (30%)",
    },
    alerts_none: "No alert.",
    alerts_low: "Low batteries",
    alerts_unavailable: "Silent devices",
    alerts_biased: "Unreliable readings",
    alerts_suspect: "Devices to watch",
    history_none: "No battery change recorded yet.",
    history_cycle: "{start} → {end}: {days} d",
    history_partial: " (partial cycle)",
    current: "Current battery: {days} d",
    percent: "{value}%",
  },
};

const SECTIONS = ["batteries", "alerts", "history"];

const STYLE = `
  :host { display:block; min-height:100%; background:var(--primary-background-color);
    color:var(--primary-text-color); font-family:var(--paper-font-body1_-_font-family, inherit); }
  :host([embedded]) { min-height:0; background:transparent; }
  .toolbar { display:flex; align-items:center; gap:8px; height:56px; padding:0 12px;
    background:var(--app-header-background-color, var(--primary-color));
    color:var(--app-header-text-color, var(--text-primary-color)); font-size:20px; }
  .toolbar.embedded { background:transparent; color:var(--primary-text-color); height:auto;
    padding:8px 16px 0; font-size:16px; }
  .toolbar .title { flex:1; }
  button { font:inherit; font-size:14px; cursor:pointer; border-radius:6px; padding:4px 10px;
    border:1px solid var(--divider-color); background:var(--card-background-color);
    color:var(--primary-text-color); }
  .toolbar button { background:transparent; border-color:currentColor; color:inherit; }
  button.primary { background:var(--primary-color); color:var(--text-primary-color); border-color:transparent; }
  .tabs { display:flex; gap:6px; padding:8px 16px 0; flex-wrap:wrap; }
  .tabs button[aria-selected="true"] { background:var(--primary-color); color:var(--text-primary-color); }
  .content { padding:16px; max-width:960px; margin:0 auto; display:flex; flex-direction:column; gap:12px; }
  .card { background:var(--card-background-color); border-radius:12px; padding:12px 16px;
    box-shadow:var(--ha-card-box-shadow, none); border:1px solid var(--divider-color); }
  .card h2 { font-size:16px; margin:0 0 8px; font-weight:500; }
  .muted { color:var(--secondary-text-color); }
  .warn { border-left:4px solid var(--warning-color, #c77c02); }
  .error { border-left:4px solid var(--error-color, #b3261e); }
  .row { padding:8px 0; border-top:1px solid var(--divider-color); }
  .row:first-of-type { border-top:none; }
  .head { display:flex; align-items:center; gap:8px; cursor:pointer; }
  .name { flex:1; min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
  .integration { font-size:12px; color:var(--secondary-text-color); }
  .pct { min-width:64px; text-align:right; white-space:nowrap; font-variant-numeric:tabular-nums; }
  .bar { position:relative; height:14px; border-radius:7px; margin-top:6px;
    background:var(--secondary-background-color, rgba(127,127,127,.15)); overflow:hidden; }
  .fill { position:absolute; left:0; top:0; bottom:0; border-radius:7px; }
  .mark { position:absolute; top:0; bottom:0; width:2px; background:var(--primary-text-color); opacity:.55; }
  .mark.extinction { background:none; border-left:2px dashed var(--error-color, #b3261e); opacity:.9; }
  .badges { display:flex; flex-wrap:wrap; gap:6px; margin-top:6px; font-size:12px; }
  .badge { border-radius:10px; padding:1px 8px; border:1px solid var(--divider-color); }
  .badge.low, .badge.unavailable { border-color:var(--error-color, #b3261e); color:var(--error-color, #b3261e); }
  .badge.biased, .badge.suspect { border-color:var(--warning-color, #c77c02); color:var(--warning-color, #c77c02); }
  .details { margin-top:8px; display:grid; gap:8px; font-size:14px; }
  .details label { display:flex; flex-wrap:wrap; align-items:center; gap:8px; }
  .details input[type=number] { width:80px; font:inherit; padding:2px 4px;
    background:var(--card-background-color); color:var(--primary-text-color);
    border:1px solid var(--divider-color); border-radius:4px; }
  .hint { font-size:12px; color:var(--secondary-text-color); }
  .question { display:flex; flex-wrap:wrap; align-items:center; gap:8px; padding:6px 0; }
  .question span { flex:1 1 240px; }
  .checks { display:grid; gap:4px; margin:6px 0; }
  ul { margin:4px 0; padding-left:20px; }
  details summary { cursor:pointer; }
`;

function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === undefined || value === null || value === false) continue;
    if (key.startsWith("on") && typeof value === "function") el.addEventListener(key.slice(2), value);
    else if (key === "style" && typeof value === "object") Object.assign(el.style, value);
    else el.setAttribute(key, value === true ? "" : String(value));
  }
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return el;
}

function fill(template, values) {
  return template.replace(/\{(\w+)\}/g, (_, key) => (key in values ? String(values[key]) : `{${key}}`));
}

function hue(level) {
  const value = Math.max(0, Math.min(100, Number(level) || 0));
  return Math.round(value * 1.2); // 0 % rouge → 100 % vert, couleurs intermédiaires entre les deux
}

class BatteryBriefPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._data = null;
    this._error = null;
    this._open = new Set();
    this._section = null;
    this._tab = "batteries";
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (this._menu) this._menu.hass = hass;
    if (first) {
      this._renderShell();
      this._load();
      this._timer = window.setInterval(() => this._load(), 60000);
    }
  }

  disconnectedCallback() {
    if (this._timer) window.clearInterval(this._timer);
    this._timer = null;
  }

  connectedCallback() {
    if (this._hass && !this._timer) this._timer = window.setInterval(() => this._load(), 60000);
  }

  set narrow(narrow) {
    this._narrow = narrow;
    if (this._menu) this._menu.narrow = narrow;
  }

  // Hub SDR (socle hub_sdr) : en mode intégré, le hub dessine la barre de titre,
  // le bouton de menu et le choix de la section.
  set hub(hub) {
    const was = this._embedded;
    this._hub = hub;
    if (this._hass && was !== this._embedded) {
      this._renderShell();
      this._renderContent();
    }
  }

  get _embedded() {
    return Boolean(this._hub && this._hub.embedded);
  }

  set section(section) {
    this._section = SECTIONS.includes(section) ? section : null;
    if (this._hass) this._renderContent();
  }

  get _current() {
    return this._embedded ? this._section || "batteries" : this._tab;
  }

  get _lang() {
    const lang = (this._hass?.language || "en").split("-")[0];
    return I18N[lang] ? lang : "en";
  }

  get _t() {
    return I18N[this._lang];
  }

  _num(value) {
    if (value === null || value === undefined) return "";
    const rounded = Math.round(Number(value) * 10) / 10;
    const text = Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1);
    return this._lang === "fr" ? text.replace(".", ",") : text;
  }

  _date(iso) {
    if (!iso) return "";
    try {
      return new Date(iso).toLocaleDateString(this._hass?.locale?.language || this._lang);
    } catch (err) {
      return iso.slice(0, 10);
    }
  }

  async _call(message) {
    try {
      this._data = await this._hass.connection.sendMessagePromise(message);
      this._error = null;
    } catch (err) {
      this._error = err?.message || String(err);
    }
    this._renderContent();
  }

  _load() {
    return this._call({ type: "battery_brief/list" });
  }

  _set(battery, changes) {
    return this._call({ type: "battery_brief/set", battery, ...changes });
  }

  _answer(battery, question, answer) {
    return this._call({ type: "battery_brief/answer", battery, question, answer });
  }

  _renderShell() {
    const t = this._t;
    const toolbar = h("div", { class: this._embedded ? "toolbar embedded" : "toolbar" });
    this._menu = null;
    if (!this._embedded) {
      this._menu = document.createElement("ha-menu-button");
      this._menu.hass = this._hass;
      this._menu.narrow = this._narrow;
      toolbar.append(this._menu, h("span", { class: "title" }, t.title));
    } else {
      toolbar.append(h("span", { class: "title" }));
    }
    toolbar.append(h("button", { onclick: () => this._load() }, t.refresh));
    this._tabs = h("div", { class: "tabs", role: "tablist" });
    this._content = h("div", { class: "content" });
    this.shadowRoot.replaceChildren(h("style", {}, STYLE), toolbar, this._tabs, this._content);
    this.toggleAttribute("embedded", this._embedded);
  }

  _renderTabs() {
    const t = this._t;
    if (this._embedded) {
      this._tabs.replaceChildren();
      return;
    }
    this._tabs.replaceChildren(
      ...SECTIONS.map((id) =>
        h(
          "button",
          {
            role: "tab",
            "aria-selected": this._tab === id ? "true" : "false",
            onclick: () => {
              this._tab = id;
              this._renderContent();
            },
          },
          t.sections[id]
        )
      )
    );
  }

  _renderContent() {
    if (!this._content) return;
    const t = this._t;
    this._renderTabs();
    if (this._error && !this._data) {
      this._content.replaceChildren(h("div", { class: "card error" }, `${t.error} : ${this._error}`));
      return;
    }
    if (!this._data) {
      this._content.replaceChildren(h("div", { class: "card muted" }, t.loading));
      return;
    }
    const parts = [];
    if (this._error) parts.push(h("div", { class: "card error" }, this._error));
    const view = this._current;
    if (view !== "history") parts.push(this._questions());
    if (view === "batteries") parts.push(...this._batteries());
    else if (view === "alerts") parts.push(this._alerts());
    else parts.push(this._history());
    this._content.replaceChildren(...parts.filter(Boolean));
  }

  // ------------------------------------------------------------ questions

  _questions() {
    const t = this._t;
    const all = this._data.batteries.filter((b) => !b.excluded);
    const fresh = all.filter((b) => b.questions.includes("new"));
    const rows = [];
    if (fresh.length) {
      const boxes = fresh.map((b) => h("input", { type: "checkbox", value: b.id }));
      rows.push(
        h("div", {}, fill(t.q_new, { count: fresh.length })),
        h("div", { class: "checks" }, fresh.map((b, i) => h("label", {}, boxes[i], " ", b.name))),
        h(
          "button",
          {
            class: "primary",
            onclick: () =>
              this._call({
                type: "battery_brief/answer_new",
                new: boxes.filter((box) => box.checked).map((box) => box.value),
              }),
          },
          t.q_new_submit
        )
      );
    }
    for (const b of all) {
      if (b.questions.includes("replaced")) {
        const text = b.replaced && b.replaced.from !== null
          ? fill(t.q_replaced, { name: b.name, before: this._num(b.replaced.from), after: this._num(b.replaced.to) })
          : fill(t.q_replaced_binary, { name: b.name });
        const answers = b.derogation ? ["keep", "range", "no"] : ["yes", "no"];
        rows.push(this._question(text, b.id, "replaced", answers));
      }
      if (b.questions.includes("derogation") && b.proposal) {
        const text = fill(t.q_derogation, {
          name: b.name,
          extinction: this._num(b.proposal.extinction),
          threshold: b.proposal.threshold,
        });
        rows.push(this._question(text, b.id, "derogation", ["confirm", "refuse"]));
      }
    }
    if (!rows.length) return null;
    return h("div", { class: "card warn" }, h("h2", {}, t.questions_title), rows);
  }

  _question(text, battery, question, answers) {
    return h(
      "div",
      { class: "question" },
      h("span", {}, text),
      answers.map((answer) =>
        h(
          "button",
          { class: answer === answers[0] ? "primary" : null, onclick: () => this._answer(battery, question, answer) },
          this._t.answers[answer]
        )
      )
    );
  }

  // ------------------------------------------------------------ piles

  _batteries() {
    const t = this._t;
    const list = this._data.batteries;
    if (!list.length) return [h("div", { class: "card muted" }, t.none)];
    const active = list.filter((b) => !b.excluded);
    const excluded = list.filter((b) => b.excluded);
    const cards = [h("div", { class: "card" }, active.map((b) => this._row(b)))];
    if (excluded.length) {
      cards.push(
        h(
          "details",
          { class: "card" },
          h("summary", {}, fill(t.excluded_title, { count: excluded.length })),
          h("div", { class: "hint" }, t.excluded_hint),
          excluded.map((b) => this._row(b))
        )
      );
    }
    return cards;
  }

  _row(b) {
    const t = this._t;
    const open = this._open.has(b.id);
    const pct = b.kind === "binary"
      ? (b.status === "low" ? t.binary_low : t.binary_ok)
      : b.level === null ? "—" : fill(t.percent, { value: this._num(b.level) });
    const head = h(
      "div",
      {
        class: "head",
        role: "button",
        tabindex: "0",
        "aria-expanded": open ? "true" : "false",
        onclick: () => {
          if (open) this._open.delete(b.id);
          else this._open.add(b.id);
          this._renderContent();
        },
      },
      h("div", { class: "name" }, b.name, " ", h("span", { class: "integration" }, b.integration || "")),
      h("div", { class: "pct" }, pct)
    );
    const parts = [head];
    if (b.kind === "level") parts.push(this._bar(b));
    parts.push(this._badges(b));
    if (open) parts.push(this._details(b));
    return h("div", { class: "row" }, parts);
  }

  _bar(b) {
    const bar = h("div", { class: "bar", role: "img", "aria-label": b.level === null ? this._t.no_level : `${this._num(b.level)} %` });
    if (b.level !== null) {
      const grey = b.status === "unavailable";
      bar.append(
        h("div", {
          class: "fill",
          style: {
            width: `${Math.max(0, Math.min(100, b.level))}%`,
            background: grey ? "var(--disabled-text-color, #9e9e9e)" : `hsl(${hue(b.level)}, 60%, 42%)`,
          },
        })
      );
    }
    bar.append(h("div", { class: "mark", style: { left: `${b.threshold}%` } }));
    if (b.biased) bar.append(h("div", { class: "mark extinction", style: { left: `${b.biased.extinction}%` } }));
    return bar;
  }

  _suspectText(b) {
    const t = this._t;
    if (b.suspect === "fast" && b.fast) {
      const hours = b.fast.hours;
      const duration = hours < 48
        ? fill(t.hours, { value: Math.round(hours) })
        : fill(t.days, { value: this._num(Math.round(hours / 2.4) / 10) });
      return fill(t.suspect_fast, { points: Math.round(b.fast.points), duration });
    }
    if (b.suspect === "fast") return t.suspect_fast_plain;
    return b.suspect === "maker" ? t.suspect_maker : t.suspect_peers;
  }

  _badges(b) {
    const t = this._t;
    const badges = [];
    if (b.status === "low") badges.push(h("span", { class: "badge low" }, t.low));
    if (b.status === "unavailable") badges.push(h("span", { class: "badge unavailable" }, fill(t.unavailable, { hours: Math.floor(b.unavailable_hours) })));
    else if (b.unavailable_hours !== null) badges.push(h("span", { class: "badge" }, fill(t.silent, { hours: Math.floor(b.unavailable_hours) })));
    if (b.biased) badges.push(h("span", { class: "badge biased" }, "⚠ ", fill(t.biased, { level: this._num(b.biased.extinction) })));
    if (b.suspect) badges.push(h("span", { class: "badge suspect" }, "⚠ ", this._suspectText(b)));
    if (b.kind === "level") badges.push(
      h("span", { class: "badge" }, `${t.threshold} : `, b.threshold_own === null && !b.derogation
        ? fill(t.threshold_default, { value: b.threshold })
        : fill(t.percent, { value: b.threshold }))
    );
    return h("div", { class: "badges" }, badges);
  }

  _details(b) {
    const t = this._t;
    const s = this._data.settings;
    const parts = [];
    if (b.kind === "level") {
      const threshold = h("input", {
        type: "number",
        min: s.threshold_min,
        max: s.threshold_max,
        step: 1,
        value: b.threshold_own === null ? "" : b.threshold_own,
        disabled: b.threshold_locked,
        "aria-label": t.threshold_own,
      });
      const autonomy = h("input", { type: "number", min: 1, max: 240, step: 1, value: b.autonomy_months ?? "", "aria-label": t.autonomy });
      parts.push(
        h(
          "label",
          {},
          t.threshold_own,
          threshold,
          h("button", {
            disabled: b.threshold_locked,
            onclick: () => this._set(b.id, { threshold: threshold.value === "" ? null : Number(threshold.value) }),
          }, t.save)
        ),
        h("div", { class: "hint" }, b.threshold_locked
          ? fill(t.threshold_locked, { date: this._date(b.derogation.confirmed), value: b.derogation.threshold })
          : fill(t.threshold_hint, { min: s.threshold_min, max: s.threshold_max })),
        h("label", {}, t.autonomy, autonomy, h("button", {
          onclick: () => this._set(b.id, { autonomy_months: autonomy.value === "" ? null : Number(autonomy.value) }),
        }, t.save)),
        h("div", { class: "hint" }, t.autonomy_hint),
        h("div", {}, fill(t.cycle, { days: this._num(b.cycle.days) }), b.cycle.partial ? t.cycle_partial : ""),
        h("div", {}, b.rate === null ? t.rate_none : fill(t.rate, { rate: this._num(b.rate) })),
        b.days_left !== null ? h("div", {}, fill(t.days_left, { days: b.days_left })) : null
      );
    }
    const exclude = h("input", { type: "checkbox", checked: b.excluded });
    exclude.addEventListener("change", () => this._set(b.id, { excluded: exclude.checked }));
    parts.push(h("label", {}, exclude, t.excluded));
    return h("div", { class: "details" }, parts.filter(Boolean));
  }

  // ------------------------------------------------------------ alertes

  _alerts() {
    const t = this._t;
    const all = this._data.batteries.filter((b) => !b.excluded);
    const groups = [
      [t.alerts_low, all.filter((b) => b.status === "low"), (b) => (b.level === null ? b.name : `${b.name} (${fill(t.percent, { value: this._num(b.level) })})`)],
      [t.alerts_unavailable, all.filter((b) => b.status === "unavailable"), (b) => `${b.name} (${fill(t.unavailable, { hours: Math.floor(b.unavailable_hours) })})`],
      [t.alerts_biased, all.filter((b) => b.biased), (b) => `${b.name} : ${fill(t.biased, { level: this._num(b.biased.extinction) })}`],
      [t.alerts_suspect, all.filter((b) => b.suspect), (b) => `${b.name} : ${this._suspectText(b)}`],
    ].filter(([, items]) => items.length);
    if (!groups.length) return h("div", { class: "card muted" }, t.alerts_none);
    return h(
      "div",
      { class: "card" },
      groups.map(([title, items, label]) => [h("h2", {}, title), h("ul", {}, items.map((b) => h("li", {}, label(b))))])
    );
  }

  // ------------------------------------------------------------ historique

  _history() {
    const t = this._t;
    const items = this._data.batteries.filter((b) => b.kind === "level" && (b.cycles.length || !b.excluded));
    const withCycles = items.filter((b) => b.cycles.length);
    if (!withCycles.length) return h("div", { class: "card muted" }, t.history_none);
    return h(
      "div",
      { class: "card" },
      withCycles.map((b) =>
        h(
          "div",
          { class: "row" },
          h("div", { class: "name" }, b.name),
          h(
            "ul",
            {},
            b.cycles.map((c) =>
              h("li", {}, fill(t.history_cycle, { start: this._date(c.start), end: this._date(c.end), days: this._num(c.days) }), c.partial ? t.history_partial : "")
            ),
            h("li", { class: "muted" }, fill(t.current, { days: this._num(b.cycle.days) }))
          )
        )
      )
    );
  }
}

if (!customElements.get("battery-brief-panel")) customElements.define("battery-brief-panel", BatteryBriefPanel);
