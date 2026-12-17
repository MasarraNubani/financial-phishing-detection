"use strict";

const content = document.querySelector("#content");
const status = document.querySelector("#status");
const refresh = document.querySelector("#refresh");
const titles = {home:"Home", overview:"Detection overview", activity:"Security events", gmail:"Gmail review", events:"Cases and alerts", models:"Model evaluation", workflow:"Detection workflow"};
let data;
let modelFilter = "all";
let reviewFilter = "All messages";
let reviewSearch = "";
let selectedMessageId;
const reviewKey = "fpd.gmail.messageReviews.v1";
const triageColors = {"Priority":"#ba405d", "Email signal only":"#bd6540",
  "Link signal only":"#98701c", "No model alert":"#198372", "Reviewed":"#5368a2"};
const colors = {CRITICAL:"#ba405d", HIGH:"#df7240", MEDIUM:"#98701c", LOW:"#198372"};
const severities = Object.keys(colors);
const detectorColors = {Email:"#6947d7", URL:"#3076d8", Login:"#16826c", Transaction:"#a56915"};

function element(tag, value, css) {
  const node = document.createElement(tag);
  if (value !== undefined) node.textContent = value;
  if (css) node.className = css;
  return node;
}

function panel(title, description) {
  const node = element("section", undefined, "panel");
  node.append(element("h2", title));
  if (description) node.append(element("p", description, "muted"));
  content.append(node);
  return node;
}

function table(parent, labels, rows) {
  if (!rows.length) {
    parent.append(element("p", "No records available.", "muted"));
    return;
  }
  const wrap = element("div", undefined, "table-wrap");
  const grid = element("table");
  const head = grid.createTHead().insertRow();
  for (const label of labels) {
    const cell = element("th", label);
    cell.scope = "col";
    head.append(cell);
  }
  const body = grid.createTBody();
  for (const values of rows) {
    const row = body.insertRow();
    for (const value of values) {
      const cell = row.insertCell();
      if (value instanceof Node) cell.append(value);
      else cell.textContent = value ?? "—";
    }
  }
  wrap.append(grid);
  parent.append(wrap);
}

function cards(items) {
  const grid = element("div", undefined, "cards");
  for (const [label, value] of items) {
    const card = element("div", undefined, "card");
    card.append(element("span", label), element("strong", value));
    grid.append(card);
  }
  content.append(grid);
}

const pct = value => Number.isFinite(value) ? (100 * value).toFixed(2) + "%" : "—";
const name = value => ({email:"Email", url:"URL", login:"Login", transaction:"Transaction"})[value] || value;
const date = value => value && !Number.isNaN(Date.parse(value)) ? new Date(value).toLocaleString() : "—";
const predictionLabel = value => value === 1 ? "Flagged" : value === 0 ? "Clear" : "—";

function groupEvents(events) {
  const messages = new Map(events.filter(row => row.event_type === "email" && row.collection_source === "gmail")
    .map(row => [row.event_id, {...row, links: []}]));
  return events.filter(row => {
    const message = messages.get(row.parent_event_id);
    if (row.event_type === "url" && row.collection_source === "gmail" && message) {
      message.links.push(row);
      return false;
    }
    return true;
  }).map(row => messages.get(row.event_id) || row);
}

function navigationLink(label, href, className) {
  const link = element("a", label, className);
  link.href = href;
  return link;
}

function home() {
  const hero = element("section", undefined, "hero");
  const intro = element("div", undefined, "hero-intro");
  const actions = element("div", undefined, "hero-actions");
  actions.append(navigationLink("Open dashboard →", "#overview", "hero-primary"),
    navigationLink("Detection workflow", "#workflow", "hero-secondary"));
  intro.append(element("p", "Financial threat detection", "hero-label"),
    element("h1", "Investigate suspicious activity"),
    element("p", "Review phishing signals from Gmail, suspicious Windows logins, and transaction detections in one workspace."),
    actions);
  const snapshot = element("div", undefined, "hero-snapshot");
  snapshot.append(element("h2", "Review queue"));
  const numbers = element("dl");
  const reviews = getReviews();
  for (const [label, count] of [
    ["Gmail messages with model signals", groupEvents(data.events).filter(row =>
      row.collection_source === "gmail" && row.event_type === "email" &&
      ["Priority", "Email signal only", "Link signal only"].includes(messageTriage(row, reviews))).length],
    ["Critical cases in recent records", data.cases.filter(row => row.current_level === "CRITICAL").length],
  ]) {
    const item = element("div");
    item.append(element("dt", label), element("dd", count.toLocaleString()));
    numbers.append(item);
  }
  snapshot.append(numbers);
  hero.append(intro, snapshot);
  content.append(hero);

  const tools = element("section", undefined, "home-tools");
  for (const [label, href, description] of [
    ["Gmail review", "#gmail", "Review messages and grouped URL evidence."],
    ["Security events", "#activity", "Filter email, URL, login and transaction detections."],
    ["Cases & alerts", "#events", "Inspect correlated events and alert history."],
    ["Model evaluation", "#models", "View test metrics for the deployed detectors."],
  ]) {
    const card = navigationLink("", href, "panel tool-card");
    card.append(element("h2", label + " →"), element("p", description, "muted"));
    tools.append(card);
  }
  content.append(tools);
  overview();
}

function overview() {
  const messages = data.gmail?.messages;
  const stored = data.events;
  const storedMessages = stored.filter(row => row.collection_source === "gmail" && row.event_type === "email");
  const grouped = groupEvents(stored);
  const gmailMessages = grouped.filter(row => row.collection_source === "gmail" && row.event_type === "email");
  const reviews = getReviews();
  content.append(element("h2", "Monitoring overview", "section-heading"));
  cards([["Recent security events", grouped.length], ["Recent incident cases", data.cases.length],
    ["Recent alerts", data.alerts.length], ["Recent Gmail messages", storedMessages.length || messages?.length || 0]]);
  const charts = element("div", undefined, "chart-grid");
  content.append(charts);
  charts.append(
    severityChart("Events by detector", "Gmail URL evidence is grouped under its message.",
      grouped, detectorColors, row => name(row.event_type)),
  );
  const timeline = panel("Events over time", "Recent event rows grouped by day in UTC. Gmail links appear under their messages.");
  const groups = new Map();
  for (const row of grouped) {
    const key = row.timestamp_utc.slice(0, 10);
    groups.set(key, (groups.get(key) || 0) + 1);
  }
  const days = [...groups].sort(([a], [b]) => a.localeCompare(b)).slice(-14);
  if (days.length) {
    const graph = element("div", undefined, "day-chart");
    const max = Math.max(...days.map(([, count]) => count));
    for (const [day, count] of days) {
      const item = element("div", undefined, "day");
      const track = element("div", undefined, "day-track");
      const fill = element("div", undefined, "day-fill");
      fill.style.height = (100 * count / max) + "%";
      track.append(fill);
      item.append(element("strong", count), track, element("span", day.slice(5)));
      item.title = day + " UTC · " + count + " events";
      graph.append(item);
    }
    timeline.append(graph);
  } else timeline.append(element("p", "No stored events to plot.", "muted"));
  charts.prepend(timeline);
  const investigation = element("div", undefined, "investigation-grid");
  content.append(investigation);
  const alerts = panel("Recent alerts");
  const cases = panel("Recent cases");
  const triage = severityChart("Gmail message triage", "Each message counts once. Priority means both detectors flagged evidence.",
    gmailMessages, triageColors, row => messageTriage(row, reviews));
  previewRecords(alerts, data.alerts, "alert_type", "correlation_level", "created_at", "View alerts");
  previewRecords(cases, data.cases, "current_pattern", "current_level", "updated_at", "View cases");
  investigation.append(alerts, cases, triage);

  const deployedURL = data.deployed_metrics?.url;
  const results = deployedDetectorResults();
  if (deployedURL) results.push({...deployedURL, model:"url"});
  if (results.length) {
    const performance = panel("Model performance", "Held-out tests for individual detectors. Each detector uses its own test dataset.");
    table(performance, ["Detector", "Precision", "Recall", "F1"], results.map(row =>
      [name(row.model), pct(row.precision), pct(row.recall), pct(row.f1)]));
    performance.append(navigationLink("Full evaluation →", "#models", "text-link"));
  }

  const recent = panel("Recent security events");
  eventTable(recent, grouped.slice(0, 8));
  const more = element("a", "Browse security events", "text-link");
  more.href = "#activity";
  recent.append(more);
}

function previewRecords(parent, records, titleKey, severityKey, dateKey, action) {
  if (!records.length) parent.append(element("p", "No records available.", "muted"));
  const items = element("ul", undefined, "record-preview");
  for (const row of records.slice(0, 4)) {
    const item = element("li");
    const label = element("div");
    label.append(element("strong", row[titleKey].replaceAll("_", " ")),
      element("time", date(row[dateKey]), "muted"));
    item.append(label, badge(row[severityKey]));
    items.append(item);
  }
  parent.append(items, navigationLink(action + " →", "#events", "text-link"));
}

function linkStatus(row) {
  return row.prediction === 1 ? "Model flagged" : row.prediction === 0 ? "Below threshold" : "Unknown";
}

function getReviews() {
  try {
    return new Map(Object.entries(JSON.parse(localStorage.getItem(reviewKey) || "{}")));
  } catch {
    return new Map();
  }
}

function messageTriage(row, reviews) {
  if (reviews.has(row.event_id)) return "Reviewed";
  const linkFlag = (refreshedLinks(row) ?? row.links)?.some(link => link.prediction === 1);
  if (row.prediction === 1) return linkFlag ? "Priority" : "Email signal only";
  if (linkFlag) return "Link signal only";
  return "No model alert";
}

function reviewControl(row, reviews) {
  const select = element("select");
  select.setAttribute("aria-label", "Review decision for " + (row.email_subject || "Gmail message"));
  for (const value of ["", "Legitimate", "Suspicious after review"]) {
    const option = element("option", value || "Set decision");
    option.value = value;
    select.append(option);
  }
  select.value = reviews.get(row.event_id) || "";
  select.addEventListener("change", () => {
    const updated = getReviews();
    if (select.value) updated.set(row.event_id, select.value);
    else updated.delete(row.event_id);
    try {
      localStorage.setItem(reviewKey, JSON.stringify(Object.fromEntries(updated)));
      render();
    } catch {
      status.textContent = "Could not save review in this browser.";
    }
  });
  return select;
}

function severityChart(title, description, stored, palette = colors, classify = row => row.severity) {
  const distribution = panel(title, description);
  const parts = Object.entries(palette).map(([label, color]) => [
    label, stored.filter(row => classify(row) === label).length, color,
  ]);
  const unknown = stored.length - parts.reduce((sum, [, count]) => sum + count, 0);
  if (unknown) parts.push(["UNKNOWN", unknown, "#64748b"]);
  const layout = element("div", undefined, "distribution");
  const ring = element("div", undefined, "donut");
  let offset = 0;
  if (stored.length) {
    const stops = parts.filter(([, count]) => count).map(([, count, color]) => {
      const start = offset;
      offset += count / stored.length * 100;
      return color + " " + start + "% " + offset + "%";
    });
    ring.style.background = "conic-gradient(" + stops.join(", ") + ")";
  }
  ring.append(element("strong", stored.length));
  ring.setAttribute("aria-hidden", "true");
  const legend = element("ul", undefined, "legend");
  for (const [level,count,color] of parts) {
    const item = element("li");
    const label = palette === colors ? badge(level) : element("span", level, "legend-label");
    if (palette !== colors) label.style.setProperty("--legend-color", color);
    item.append(label, element("strong", count));
    legend.append(item);
  }
  layout.append(ring, legend);
  distribution.append(layout);
  return distribution;
}

function badge(level) {
  return element("span", level || "UNKNOWN", "severity " + (level || "").toLowerCase());
}

function eventTable(parent, events) {
  table(parent, ["Time", "Source", "Event", "Prediction", "Model score", "Severity", "Links", "Record"], events.map(row => [
    date(row.timestamp_utc), ({gmail:"Gmail", windows_security:"Windows Security"})[row.collection_source] || "—",
    eventDescription(row),
    isGmailLink(row) ? linkStatus(row) : predictionLabel(row.prediction),
    pct(row.score), isGmailLink(row) ? "—" : badge(row.severity), linkDetails(row), eventRecord(row),
  ]));
}

function eventRecord(row) {
  const details = element("details", undefined, "link-details event-record");
  details.append(element("summary", "Details"), element("p", row.linked_identity), element("code", row.event_id));
  return details;
}

function isGmailLink(row) {
  return row.collection_source === "gmail" && row.event_type === "url";
}

function eventDescription(row) {
  if (row.event_type !== "email" || row.collection_source !== "gmail") {
    if (row.event_type === "login" && row.collection_source === "windows_security") return "Windows sign-in";
    return ({login:"Login assessment", url:"URL inspection", transaction:"Transaction inspection"})[row.event_type] || name(row.event_type);
  }
  const description = element("div", undefined, "event-description");
  const sender = row.email_sender === "unknown" ? "" : row.email_sender;
  description.append(element("strong", row.email_subject || (sender ? "(No subject)" : "Gmail message")));
  description.append(element("div", sender || "Sender unavailable", "muted"));
  return description;
}

function matchingScan(row) {
  if (!row.links || !row.email_subject || !row.email_sender || row.email_sender === "unknown") return null;
  const matches = (data?.gmail?.messages || []).filter(message =>
    Array.isArray(message.detections)
    && message.subject === row.email_subject
    && message.sender === row.email_sender
    && Date.parse(message.received_at) === Date.parse(row.timestamp_utc));
  return matches.length === 1 ? matches[0] : null;
}

function refreshedLinks(row) {
  const match = matchingScan(row);
  if (!match) return null;
  return scanLinks(match);
}

function scanLinks(message) {
  return (message.detections || []).filter(item => item.type === "url" && currentDetectorResult(item, "type")).map(item => ({
    ...item, link_hostname: item.hostname, link_scheme: item.scheme,
  }));
}

function currentDetectorResult(row, typeKey = "event_type") {
  const version = {email:"XGBoost_Email_NewSplit", url:"URL XGBoost - PhiUSIIL New Split"}[row[typeKey]];
  return !version || row.model_version === version;
}

function linkDestination(host, path, reference, pathOnly = false) {
  if (!host && !pathOnly) return "Not recorded";
  const preview = element("div", undefined, "link-preview");
  if (host) preview.append(element("strong", host));
  preview.append(element("div", path || "Path not recorded", "muted"));
  if (reference) preview.append(element("small", "Ref " + reference, "muted"));
  return preview;
}

function linkDetails(row) {
  const refreshed = refreshedLinks(row);
  const links = refreshed ?? row.links;
  if (!links) return "—";
  if (!links.length) return "No current URL results";
  const details = element("details", undefined, "link-details");
  details.append(element("summary", links.length === 1 ? "View 1 link" : "View " + links.length + " links"));
  if (refreshed) details.append(element("p", "Link evidence from the latest Inbox scan.", "muted"));
  if (links.some(link => link.quoted)) {
    details.append(element("p", "Includes links from quoted or forwarded content.", "muted"));
  }
  if (links.some(link => !link.link_hostname)) {
    details.append(element("p", "Some older detections lack destination metadata. Check the message in Gmail or use a fresh Inbox scan before recording a decision.", "muted"));
  }
  showLinkGroups(details, links);
  return details;
}

function activity() {
  const node = panel("Stored events", "Gmail links are grouped under their message. A flagged item crossed its detector threshold. The model score is an estimate.");
  const grouped = groupEvents(data.events);
  const filters = element("div", undefined, "filters");
  const kind = element("select");
  const severity = element("select");
  for (const [select, label, values] of [[kind, "Detector", ["email","url","login","transaction"]], [severity, "Severity", severities]]) {
    const wrapper = element("label", label);
    for (const value of ["", ...values]) {
      const option = element("option", value ? name(value) : "All");
      option.value = value;
      select.append(option);
    }
    wrapper.append(select);
    filters.append(wrapper);
  }
  const results = element("div");
  function update() {
    const matches = row => (!kind.value || row.event_type === kind.value) &&
      (!severity.value || (!isGmailLink(row) && row.severity === severity.value));
    const rows = grouped.filter(row => matches(row) || row.links?.some(matches));
    results.replaceChildren(element("p", rows.length + " matching rows", "muted"));
    eventTable(results, rows);
  }
  filters.addEventListener("change", update);
  node.append(filters, results);
  update();
}

function gmail() {
  const live = groupEvents(data.events).filter(row => row.collection_source === "gmail" && row.event_type === "email");
  const matched = new Set(live.map(matchingScan));
  const manual = (data.gmail?.messages || []).filter(message => !matched.has(message) &&
    message.detections?.some(item => item.type === "email" && currentDetectorResult(item, "type")));
  if (live.length || manual.length) {
    const reviews = getReviews();
    const toolbar = element("div", undefined, "review-toolbar");
    const filter = element("select");
    filter.setAttribute("aria-label", "Review category");
    for (const category of ["All messages", ...Object.keys(triageColors)]) {
      const count = category === "All messages" ? live.length : live.filter(row => messageTriage(row, reviews) === category).length;
      const option = element("option", category + " (" + count + ")");
      option.value = category;
      filter.append(option);
    }
    filter.value = reviewFilter;
    const search = element("input");
    search.type = "search";
    search.placeholder = "Search subject or sender";
    search.setAttribute("aria-label", search.placeholder);
    search.value = reviewSearch;
    toolbar.append(search, filter);
    const workspace = element("div", undefined, "mail-workspace");
    const list = element("section", undefined, "mail-list panel");
    list.setAttribute("aria-label", "Matching Gmail messages");
    const detail = element("section", undefined, "mail-detail panel");
    detail.setAttribute("aria-label", "Selected Gmail message");
    workspace.append(list, detail);
    content.append(toolbar, workspace);

    function update() {
      const query = reviewSearch.trim().toLowerCase();
      const rows = live.filter(row =>
        (reviewFilter === "All messages" || messageTriage(row, reviews) === reviewFilter) &&
        [row.email_subject, row.email_sender].join(" ").toLowerCase().includes(query));
      const selected = rows.find(row => row.event_id === selectedMessageId) || rows[0];
      selectedMessageId = selected?.event_id;
      list.replaceChildren(element("h2", rows.length + (rows.length === 1 ? " message" : " messages")));
      for (const row of rows) {
        const button = element("button", undefined, "mail-row");
        button.setAttribute("aria-pressed", String(row === selected));
        button.append(
          element("strong", row.email_subject || "Gmail message"),
          element("span", row.email_sender === "unknown" ? "" : row.email_sender, "muted"),
          element("span", messageTriage(row, reviews) + " · " + date(row.timestamp_utc), "mail-meta"),
        );
        button.addEventListener("click", () => {
          selectedMessageId = row.event_id;
          update();
          list.querySelector('[aria-pressed="true"]')?.focus();
        });
        list.append(button);
      }
      detail.replaceChildren();
      if (selected) showMailDetail(detail, selected, reviews);
      else detail.append(element("p", "No messages match this view.", "muted"));
    }
    filter.addEventListener("change", () => { reviewFilter = filter.value; update(); });
    search.addEventListener("input", () => { reviewSearch = search.value; update(); });
    update();
  } else {
    panel("No Gmail messages yet", "Messages will appear here after an Inbox scan.");
  }
  if (manual.length) {
    const supplemental = element("details", undefined, "panel");
    supplemental.append(element("summary", "Additional Inbox scan messages (" + manual.length + ")"));
    for (const message of manual) {
      const item = element("details");
      item.append(element("summary", message.subject || "Message " + message.message));
      const email = message.detections.find(result => result.type === "email");
      item.append(element("p", "Email model: " + predictionLabel(email.prediction) + " · " + pct(email.score)));
      item.append(element("p", [message.sender, message.status?.replaceAll("_", " ")].filter(Boolean).join(" · "), "muted"));
      showLinkGroups(item, scanLinks(message));
      supplemental.append(item);
    }
    content.append(supplemental);
  }
}

function showMailDetail(parent, row, reviews) {
  parent.append(element("h2", row.email_subject || "Gmail message"));
  parent.append(element("p", row.email_sender && row.email_sender !== "unknown" ? row.email_sender : "Sender unavailable", "muted"));
  parent.append(element("p", date(row.timestamp_utc), "mail-meta"));
  const decision = element("div", undefined, "mail-decision");
  const label = element("label", "Your decision");
  label.append(reviewControl(row, reviews));
  decision.append(element("p", "Email model: " + predictionLabel(row.prediction) + " · " + pct(row.score)), label);
  parent.append(decision);
  const refreshed = refreshedLinks(row);
  const links = refreshed ?? row.links;
  parent.append(element("h3", "Links (" + links.length + ")"));
  if (links.some(link => link.quoted)) parent.append(element("p", "Includes quoted or forwarded links.", "muted"));
  showLinkGroups(parent, links);
}

function isSafeLinksWrapper(host) {
  return ["safelinks.protection.outlook.com", "safelink.emails.azure.net"]
    .some(domain => host === domain || host.endsWith("." + domain));
}

function groupLinkEvidence(links) {
  const groups = new Map();
  for (const link of links) {
    const host = (link.link_hostname || "").trim().toLowerCase().replace(/\.$/, "");
    if (!groups.has(host)) groups.set(host, {host, items: [], flagged: 0, wrapped: isSafeLinksWrapper(host)});
    const group = groups.get(host);
    group.items.push(link);
    if (link.prediction === 1) group.flagged++;
  }
  return [...groups.values()].sort((a, b) =>
    Number(Boolean(b.flagged)) - Number(Boolean(a.flagged)) || Number(b.wrapped) - Number(a.wrapped) ||
    a.host.localeCompare(b.host));
}

function showLinkGroups(parent, links) {
  if (!links.length) {
    parent.append(element("p", "No results from the current URL model for this message.", "muted"));
    return;
  }
  const versions = [...new Set(links.map(link => link.model_version || "Earlier scan"))];
  parent.append(element("p", "URL model: " + versions.join(", "), "muted"));
  const groups = groupLinkEvidence(links);
  const flaggedHosts = groups.filter(group => group.host && group.flagged).length;
  const unknownFlag = groups.some(group => !group.host && group.flagged);
  parent.append(element("p", flaggedHosts + " recorded hostnames with model flags" +
    (unknownFlag ? " · Additional flags without a recorded hostname" : ""), "muted"));
  for (const {host, items, flagged, wrapped} of groups) {
    const group = element("details", undefined, "destination-group");
    const summary = element("summary");
    summary.append(element("strong", host || "Hostname not recorded"),
      element("span", flagged + " of " + items.length + " flagged", "muted"));
    if (wrapped) summary.append(element("span", "Redirect · Destination unverified", "muted"));
    group.append(summary);
    table(group, ["Path and reference", "Connection", "Model score", "Signal"], items.map(link =>
      [linkDestination("", link.path_preview, link.link_ref, true), link.link_scheme, pct(link.score),
        wrapped ? linkStatus(link) + " · Wrapper URL" : linkStatus(link)]));
    parent.append(group);
  }
}

function events() {
  const cases = panel("Incident cases", "Case summaries reflect correlation history. Event details show current detector results.");
  const byId = new Map(data.events.map(row => [row.event_id, row]));
  const groupedById = new Map(groupEvents(data.events).map(row => [row.event_id, row]));
  const casesById = new Map();
  for (const row of data.cases) {
    const detail = element("details");
    detail.id = "case-" + row.case_id;
    casesById.set(row.case_id, detail);
    const summary = element("summary", row.current_pattern.replaceAll("_", " ") + " · " + date(row.updated_at));
    summary.append(" ", badge(row.current_level));
    detail.append(summary, element("p", row.case_id, "muted"));
    table(detail, ["Recorded", "Correlated pattern", "Severity", "Events"], data.history
      .filter(item => item.case_id === row.case_id)
      .map(item => [date(item.recorded_at), item.attack_pattern.replaceAll("_"," "),
        badge(item.correlation_level), item.event_count]));
    const evidence = new Map();
    for (const id of JSON.parse(row.event_ids || "[]")) {
      const event = byId.get(id);
      if (!event) continue;
      const parent = event.collection_source === "gmail" ? groupedById.get(event.parent_event_id) : null;
      const display = parent || groupedById.get(id) || event;
      evidence.set(display.event_id, display);
    }
    detail.append(element("h3", "Case events in the current event view"));
    eventTable(detail, [...evidence.values()]);
    cases.append(detail);
  }
  if (!data.cases.length) cases.append(element("p", "No incident cases available.", "muted"));
  table(panel("Alert history", "Open a case to inspect its associated events."),
    ["Case", "Alert type", "Severity", "Time"], data.alerts.map(row =>
      [caseControl(row.case_id, casesById), row.alert_type.replaceAll("_", " "), row.correlation_level, date(row.created_at)]));
}

function caseControl(id, cases) {
  const detail = cases.get(id);
  if (!detail) return id;
  const button = element("button", "View case", "case-control");
  button.addEventListener("click", () => {
    detail.open = true;
    detail.querySelector("summary").focus();
    detail.scrollIntoView({block:"start"});
  });
  return button;
}

function workflow() {
  const node = panel("Detection pipeline", "Follow the stages available in the current local project.");
  const steps = element("ol", undefined, "workflow");
  for (const [title, detail] of [
    ["Collect", "Gmail Inbox batch, Windows Security events and structured transaction inputs."],
    ["Prepare", "Parse email bodies, extract URLs and build the features required by each detector."],
    ["Classify", "Score email, URL, login and transaction inputs with the trained classifiers."],
    ["Correlate", "Group related stored events into cases and record alert history."],
    ["Review", "Inspect stored events, case histories, Gmail batch results and model evaluation."],
  ]) {
    const step = element("li");
    step.append(element("h3", title), element("p", detail, "muted"));
    steps.append(step);
  }
  node.append(steps);
  panel("Gmail review", "Saved Inbox scans appear in Gmail scans. Case history covers events fed to the persistent correlation pipeline.");
}

function models() {
  const evaluation = data.deployed_metrics?.url;
  if (evaluation) {
    table(panel("Current URL model", "PhiUSIIL test with registrable domains excluded from candidate training."),
      ["Model", "Threshold", "Precision", "Recall", "F1", "AP", "TN", "FP", "FN", "TP"],
      [["Balanced PhiUSIIL XGBoost", evaluation.threshold.toFixed(6), pct(evaluation.precision), pct(evaluation.recall),
        pct(evaluation.f1), pct(evaluation.average_precision), evaluation.tn, evaluation.fp, evaluation.fn, evaluation.tp]]);
  }
  const node = panel("Other deployed detectors");
  table(node, ["Model", "Threshold", "Precision", "Recall", "F1", "AP", "TN", "FP", "FN", "TP"],
    deployedDetectorResults().map(row => [
      row.model === "email" ? "Email · XGBoost" : name(row.model), row.threshold.toFixed(6), pct(row.precision), pct(row.recall),
      pct(row.f1), pct(row.pr_auc_average_precision), row.true_negative, row.false_positive,
      row.false_negative, row.true_positive,
    ]));
  const comparison = panel("Classifier comparison", "Thresholds selected on validation. Results shown on test.");
  const label = element("label", "Detector ");
  const select = element("select");
  for (const task of ["all", "login", "transaction"]) {
    const option = element("option", task === "all" ? "All detectors" : name(task));
    option.value = task;
    select.append(option);
  }
  select.value = modelFilter;
  select.addEventListener("change", () => {
    modelFilter = select.value;
    render();
    content.querySelector("select").focus();
  });
  label.append(select);
  comparison.append(label);
  table(comparison, ["Detector", "Classifier", "F1", "AP", "False positives", "False negatives"],
    data.comparison.filter(row => !["email", "url"].includes(row.task) && (modelFilter === "all" || row.task === modelFilter)).map(row =>
      [name(row.task), row.classifier, pct(row.test.f1), pct(row.test.average_precision), row.test.fp, row.test.fn]));
  table(panel("Class distributions"), ["Model", "Split", "Negative", "Positive", "Positive share"],
    [...Object.entries(data.deployed_metrics?.split_counts || {}).flatMap(([model, splits]) =>
      Object.entries(splits).map(([split, counts]) => ({
        model, split, negative_samples:counts.benign, positive_samples:counts.phishing,
        positive_percentage:100 * counts.phishing / (counts.benign + counts.phishing),
      }))), ...(data.evaluation.class_distributions || []).filter(row => !["email","url"].includes(row.model))].map(row =>
      [name(row.model), row.split, row.negative_samples, row.positive_samples, pct(row.positive_percentage / 100)]));
  const limitations = panel("Evaluation scope");
  for (const note of data.evaluation.methodology?.limitations || []) {
    limitations.append(element("p", note, "muted"));
  }
}

function deployedDetectorResults() {
  const rows = (data.evaluation?.results || []).filter(row => !["email","url"].includes(row.model));
  const email = data.deployed_metrics?.email;
  if (email) rows.unshift({...email, model:"email", pr_auc_average_precision:email.average_precision,
    true_negative:email.tn, false_positive:email.fp, false_negative:email.fn, true_positive:email.tp});
  return rows;
}

function render() {
  const requested = location.hash.slice(1);
  const view = Object.hasOwn(titles, requested) ? requested : "home";
  document.body.dataset.view = view;
  document.querySelector("#title").textContent = titles[view];
  for (const link of document.querySelectorAll("nav a")) {
    if (link.hash === "#" + view) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (!data) return;
  for (const report of document.querySelectorAll(".report")) report.hidden = !data.report;
  content.replaceChildren();
  ({home, overview, activity, gmail, events, models, workflow})[view]();
}

const refreshInterval = 15000;
let lastPayload;

async function load(automatic = false) {
  if (refresh.disabled) return;
  // Keep open event details and active filters in place while the analyst is using them.
  if (automatic && (document.hidden || content.querySelector("details[open]") ||
      content.contains(document.activeElement))) return;
  refresh.disabled = true;
  if (!automatic) status.textContent = "Loading project data…";
  try {
    const response = await fetch("/api/dashboard", {cache:"no-store"});
    if (!response.ok) throw new Error("Dashboard API unavailable");
    const payload = await response.text();
    if (payload !== lastPayload) {
      const filterValues = [...content.querySelectorAll(".filters select")].map(select => select.value);
      data = JSON.parse(payload);
      data.events = data.events.filter(row => currentDetectorResult(row));
      render();
      for (const [index, select] of [...content.querySelectorAll(".filters select")].entries()) {
        if (filterValues[index] !== undefined) select.value = filterValues[index];
      }
      content.querySelector(".filters select")?.dispatchEvent(new Event("change", {bubbles:true}));
      lastPayload = payload;
    }
    const ready = "Local project data · Auto-refresh every 15 seconds";
    if (status.textContent !== ready) status.textContent = ready;
  } catch {
    status.textContent = "Could not load project data. Check the dashboard terminal and try Refresh data.";
  } finally {
    refresh.disabled = false;
  }
}

window.addEventListener("hashchange", render);
refresh.addEventListener("click", () => load());
window.setInterval(() => load(true), refreshInterval);
load();
