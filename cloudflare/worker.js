import ICAL from "ical.js";
const OWNER = "sandy6675";
const REPO = "kindle-daily-board";
const BRANCH = "main";
const TZ = "Asia/Shanghai";
const MAX_BODY_BYTES = 1024 * 1024;

function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
      "access-control-allow-origin": "*",
      "access-control-allow-methods": "GET, POST, OPTIONS",
      "access-control-allow-headers": "authorization, content-type",
    },
  });
}

function localDateString(date = new Date()) {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: TZ, year: "numeric", month: "2-digit", day: "2-digit",
  }).formatToParts(date);
  const p = Object.fromEntries(parts.map(x => [x.type, x.value]));
  return p.year + "-" + p.month + "-" + p.day;
}

function addDays(isoDate, days) {
  const [y, m, d] = isoDate.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + days));
  return dt.getUTCFullYear() + "-" +
    String(dt.getUTCMonth() + 1).padStart(2, "0") + "-" +
    String(dt.getUTCDate()).padStart(2, "0");
}

function parseDate(value) {
  if (value == null || value === "") return null;
  if (typeof value === "number") {
    const ms = value < 100000000000 ? value * 1000 : value;
    const d = new Date(ms);
    return Number.isNaN(d.getTime()) ? null : d;
  }
  if (typeof value === "object") {
    value = value.dateTime || value.iso8601 || value.value || value.timestamp || "";
  }
  if (typeof value !== "string") return null;
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? null : d;
}

function dateAndTime(date) {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: TZ, year: "numeric", month: "2-digit", day: "2-digit",
  }).formatToParts(date);
  const p = Object.fromEntries(parts.map(x => [x.type, x.value]));
  const dateText = p.year + "-" + p.month + "-" + p.day;
  const timeText = new Intl.DateTimeFormat("en-GB", {
    timeZone: TZ, hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  }).format(date);
  return { date: dateText, time: timeText };
}

function asArray(value) {
  if (Array.isArray(value)) return value;
  if (value && typeof value === "object") {
    if (Array.isArray(value.events)) return value.events;
    if (Array.isArray(value.items)) return value.items;
    if (Array.isArray(value.value)) return value.value;
  }
  return [];
}

function textValue(value) {
  if (typeof value === "string") return value.trim();
  if (typeof value === "number") return String(value);
  if (value && typeof value === "object") {
    return String(value.title || value.name || value.value || "").trim();
  }
  return "";
}

function normalizeEvents(raw, calendarName, minDate, maxDate) {
  return asArray(raw).map(item => {
    if (!item || typeof item !== "object") return null;
    const title = textValue(item.title || item.name || item.summary);
    const start = parseDate(
      item.startDate ?? item.start_date ?? item.start ?? item.date ??
      item.startDateTime ?? item.startTime
    );
    if (!title || !start) return null;
    const dt = dateAndTime(start);
    if (dt.date < minDate || dt.date > maxDate) return null;
    const allDay = item.isAllDay === true || item.allDay === true;
    return {
      date: dt.date,
      time: allDay ? "" : dt.time,
      title: title,
      calendar: calendarName,
    };
  }).filter(Boolean);
}

function normalizeReminders(raw) {
  return asArray(raw).map(item => {
    if (!item || typeof item !== "object") return null;
    const title = textValue(item.title || item.name || item.text);
    const completed = item.isCompleted === true || item.completed === true;
    if (!title || completed) return null;
    return { title: title, completed: false };
  }).filter(Boolean);
}

async function githubRequest(path, token, options = {}) {
  const response = await fetch("https://api.github.com/repos/" + OWNER + "/" + REPO + "/contents/" + path, {
    ...options,
    headers: {
      "authorization": "Bearer " + token,
      "accept": "application/vnd.github+json",
      "x-github-api-version": "2022-11-28",
      "content-type": "application/json",
      "user-agent": "kindle-daily-board-cloudflare-worker",
      ...(options.headers || {}),
    },
  });
  const body = await response.text();
  let data;
  try { data = body ? JSON.parse(body) : {}; } catch { data = { message: body }; }
  if (!response.ok) {
    throw new Error("GitHub " + response.status + ": " + (data.message || "request failed"));
  }
  return data;
}

async function updateGithubFile(path, content, token) {
  const current = await githubRequest(path, token, { method: "GET" });
  const response = await githubRequest(path, token, {
    method: "PUT",
    body: JSON.stringify({
      message: "Sync iPhone calendar and reminders (" + new Date().toISOString() + ")",
      content: btoa(unescape(encodeURIComponent(content))),
      sha: current.sha,
      branch: BRANCH,
    }),
  });
  return response.commit && response.commit.sha ? response.commit.sha : null;
}

async function readGithubJson(path, token) {
  const file = await githubRequest(path, token, { method: "GET" });
  const binary = atob(file.content.replace(/\\s/g, ""));
  const bytes = Uint8Array.from(binary, ch => ch.charCodeAt(0));
  return JSON.parse(new TextDecoder("utf-8").decode(bytes));
}


const MAX_ICS_BYTES = 2 * 1024 * 1024;

function icsDate(icalTime, fallbackTimezone) {
  if (icalTime.isDate) return { date: icalTime.toString().slice(0, 10), time: "" };
  const zone = icalTime.timezone || fallbackTimezone || "floating";
  const tz = zone !== "floating" ? zone : TZ;
  const localAsUtc = Date.UTC(icalTime.year, icalTime.month - 1, icalTime.day,
    icalTime.hour, icalTime.minute, icalTime.second);
  let instant = localAsUtc;
  if (tz !== "UTC" && tz !== "Etc/UTC" && tz !== "GMT" && tz !== "Z") {
    const fmt = new Intl.DateTimeFormat("en-CA", {
      timeZone: tz, year: "numeric", month: "2-digit", day: "2-digit",
      hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23",
    });
    for (let i = 0; i < 3; i++) {
      const p = Object.fromEntries(fmt.formatToParts(new Date(instant)).map(x => [x.type, x.value]));
      const represented = Date.UTC(Number(p.year), Number(p.month) - 1, Number(p.day),
        Number(p.hour), Number(p.minute), Number(p.second));
      instant += localAsUtc - represented;
    }
  }
  return dateAndTime(new Date(instant));
}

async function readIcsCalendar(url, calendarName, minDate, maxDate) {
  if (!url) throw new Error(calendarName + " ICS URL is not configured.");
  let fetchUrl = String(url).trim().replace(/^webcals?:\/\//i, "https://");
  const requestHeaders = { "accept": "text/calendar, text/plain;q=0.9, */*;q=0.8", "user-agent": "KindleDailyBoard/1.0" };
  let response;
  for (let redirects = 0; redirects <= 5; redirects++) {
    response = await fetch(fetchUrl, { headers: requestHeaders, redirect: "manual" });
    if (![301, 302, 303, 307, 308].includes(response.status)) break;
    const location = response.headers.get("location");
    if (!location) break;
    fetchUrl = new URL(location, fetchUrl).href.replace(/^webcals?:\/\//i, "https://");
  }
  if (!response || !response.ok) throw new Error(calendarName + " ICS fetch failed: HTTP " + (response ? response.status : "no response"));
  const buffer = await response.arrayBuffer();
  if (buffer.byteLength > MAX_ICS_BYTES) throw new Error(calendarName + " ICS exceeds 2 MB.");
  const icsText = new TextDecoder("utf-8").decode(buffer);
  if (!icsText.includes("BEGIN:VCALENDAR")) throw new Error(calendarName + " response is not a valid iCalendar feed.");

  const root = new ICAL.Component(ICAL.parse(icsText));
  const components = root.getAllSubcomponents("vevent");
  const output = [];
  let expanded = 0;

  for (const component of components) {
    const event = new ICAL.Event(component);
    if (!event.summary || !event.startDate || String(component.getFirstPropertyValue("status") || "").toUpperCase() === "CANCELLED") continue;
    const iterator = event.iterator();
    let occurrence = iterator.next();
    while (occurrence && expanded < 50000) {
      expanded += 1;
      const dt = icsDate(occurrence, event.startDate.timezone);
      if (dt.date > maxDate) break;
      if (dt.date >= minDate) {
        output.push({ date: dt.date, time: dt.time, title: String(event.summary).trim(), calendar: calendarName });
      }
      if (!event.isRecurring()) break;
      occurrence = iterator.next();
    }
    if (expanded >= 50000) throw new Error(calendarName + " recurrence expansion exceeded the safety limit.");
  }
  return output;
}

async function syncIcloudCalendars(env) {
  if (!env.GITHUB_TOKEN) throw new Error("Worker secret GITHUB_TOKEN is not configured.");
  if (!env.WORK_ICS_URL) {
    throw new Error("WORK_ICS_URL secret is not configured.");
  }
  const today = localDateString();
  const lastDay = addDays(today, 9);
  const [work, birthdays] = await Promise.all([
    readIcsCalendar(env.WORK_ICS_URL, "Work", today, lastDay),
    env.BIRTHDAYS_ICS_URL
      ? readIcsCalendar(env.BIRTHDAYS_ICS_URL, "Birthdays", today, lastDay)
      : Promise.resolve([]),
  ]);
  const events = [...work, ...birthdays].sort((a, b) =>
    a.date.localeCompare(b.date) || a.time.localeCompare(b.time) || a.title.localeCompare(b.title, "zh-CN")
  );
  const updatedAt = new Date().toISOString();
  const content = JSON.stringify({ updatedAt, events }, null, 2) + "\n";
  const commit = await updateGithubFile("data/calendar.json", content, env.GITHUB_TOKEN);
  return { ok: true, updatedAt, calendarEvents: events.length, workEvents: work.length,
    birthdayEvents: birthdays.length, dateRange: { from: today, through: lastDay }, commit };
}

export default {
  async scheduled(controller, env, ctx) {
    ctx.waitUntil(syncIcloudCalendars(env).then(result => console.log("iCloud calendar sync:", JSON.stringify(result))).catch(error => console.error("iCloud calendar sync failed:", String(error.message || error))));
  },
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "OPTIONS") return json({ ok: true });
    if (url.pathname === "/health") {
      if (request.method !== "GET") return json({ ok: false, error: "GET required." }, 405);
      return json({
        ok: true,
        service: "kindle-board-sync",
        status: "healthy",
        icalConfigured: Boolean(env.WORK_ICS_URL),
        workIcalConfigured: Boolean(env.WORK_ICS_URL),
        birthdaysIcalConfigured: Boolean(env.BIRTHDAYS_ICS_URL),
        checkedAt: new Date().toISOString(),
      });
    }
    if (url.pathname === "/sync-ical") {
      if (request.method !== "POST") return json({ ok: false, error: "POST required." }, 405);
      const auth = request.headers.get("authorization") || "";
      const supplied = auth.startsWith("Bearer ") ? auth.slice(7).trim() : "";
      if (!env.SYNC_SECRET || supplied !== env.SYNC_SECRET) return json({ ok: false, error: "Unauthorized." }, 401);
      try { return json(await syncIcloudCalendars(env)); }
      catch (error) { return json({ ok: false, error: String(error.message || error) }, 502); }
    }
    if (url.pathname !== "/sync") return json({ ok: false, error: "Not found. Use GET /health, POST /sync or POST /sync-ical." }, 404);
    if (request.method !== "POST") return json({ ok: false, error: "POST required." }, 405);

    const auth = request.headers.get("authorization") || "";
    const supplied = auth.startsWith("Bearer ") ? auth.slice(7).trim() : "";
    if (!env.SYNC_SECRET || supplied !== env.SYNC_SECRET) {
      return json({ ok: false, error: "Unauthorized." }, 401);
    }
    if (!env.GITHUB_TOKEN) {
      return json({ ok: false, error: "Worker secret GITHUB_TOKEN is not configured." }, 500);
    }

    const bodyBytes = await request.arrayBuffer();
    if (bodyBytes.byteLength > MAX_BODY_BYTES) {
      return json({ ok: false, error: "Payload too large." }, 413);
    }

    let payload;
    try { payload = JSON.parse(new TextDecoder().decode(bodyBytes)); }
    catch { return json({ ok: false, error: "Request body must be valid JSON." }, 400); }
    if (!payload || typeof payload !== "object") {
      return json({ ok: false, error: "JSON object required." }, 400);
    }

    const today = localDateString();
    const lastDay = addDays(today, 9);
    let existingCalendar = { events: [] };
    try {
      existingCalendar = await readGithubJson("data/calendar.json", env.GITHUB_TOKEN);
    } catch (error) {
      return json({ ok: false, error: "Could not preserve existing Work calendar: " + String(error.message || error) }, 502);
    }
    const workEvents = (Array.isArray(existingCalendar.events) ? existingCalendar.events : [])
      .filter(item => item && item.calendar === "Work");
    const events = [
      ...normalizeEvents(workEvents, "Work", today, lastDay),
      ...normalizeEvents(payload.birthdays, "Birthdays", today, lastDay),
    ].sort((a, b) => a.date.localeCompare(b.date) ||
      a.time.localeCompare(b.time) || a.title.localeCompare(b.title, "zh-CN"));

    const reminders = normalizeReminders(payload.reminders);
    const updatedAt = new Date().toISOString();
    const calendarJson = JSON.stringify({ updatedAt: updatedAt, events: events }, null, 2) + "\n";
    const remindersJson = JSON.stringify({ updatedAt: updatedAt, items: reminders }, null, 2) + "\n";

    try {
      await updateGithubFile("data/calendar.json", calendarJson, env.GITHUB_TOKEN);
      await updateGithubFile("data/reminders.json", remindersJson, env.GITHUB_TOKEN);
      return json({
        ok: true,
        updatedAt: updatedAt,
        calendarEvents: events.length,
        reminders: reminders.length,
        dateRange: { from: today, through: lastDay },
      });
    } catch (error) {
      return json({ ok: false, error: String(error.message || error) }, 502);
    }
  },
};