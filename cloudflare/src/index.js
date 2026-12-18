const STATUS_PATH = "/v1/status";
const RESERVATION_PATH = "/v1/reservations";
const EXHAUSTED_PATH = "/v1/exhausted";
const RESERVATION_NEURONS = 232;
const DAILY_NEURON_BUDGET = 8_000;
const DURABLE_OBJECT_NAME = "error-explainer-daily-budget";

function jsonResponse(body, status = 200) {
  return Response.json(body, { status });
}

function hasValidSecret(providedSecret, expectedSecret) {
  if (!providedSecret || !expectedSecret) {
    return false;
  }

  const providedBytes = new TextEncoder().encode(providedSecret);
  const expectedBytes = new TextEncoder().encode(expectedSecret);
  if (providedBytes.length !== expectedBytes.length) {
    return false;
  }

  let difference = 0;
  for (let index = 0; index < expectedBytes.length; index += 1) {
    difference |= providedBytes[index] ^ expectedBytes[index];
  }
  return difference === 0;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (![STATUS_PATH, RESERVATION_PATH, EXHAUSTED_PATH].includes(url.pathname)) {
      return jsonResponse({ error: { code: "not_found" } }, 404);
    }

    const expectedMethod = url.pathname === STATUS_PATH ? "GET" : "POST";
    if (request.method !== expectedMethod) {
      return jsonResponse({ error: { code: "method_not_allowed" } }, 405);
    }

    const expectedSecret = env.QUOTA_WORKER_SHARED_SECRET;
    if (!expectedSecret) {
      return jsonResponse({ error: { code: "not_configured" } }, 503);
    }

    const authorization = request.headers.get("Authorization") ?? "";
    const providedSecret = authorization.startsWith("Bearer ")
      ? authorization.slice("Bearer ".length)
      : "";
    if (!hasValidSecret(providedSecret, expectedSecret)) {
      return jsonResponse({ error: { code: "unauthorized" } }, 401);
    }

    const durableObjectId = env.DAILY_BUDGET.idFromName(DURABLE_OBJECT_NAME);
    const durableObject = env.DAILY_BUDGET.get(durableObjectId);
    const internalPath = {
      [STATUS_PATH]: "/status",
      [RESERVATION_PATH]: "/reserve",
      [EXHAUSTED_PATH]: "/exhausted",
    }[url.pathname];
    try {
      return await durableObject.fetch(`https://quota.internal${internalPath}`, {
        method: request.method,
      });
    } catch {
      return jsonResponse({ error: { code: "quota_unavailable" } }, 503);
    }
  },
};

export class DailyNeuronBudget {
  constructor(state) {
    this.state = state;
    this.sql = state.storage.sql;
    this.sql.exec(`
      CREATE TABLE IF NOT EXISTS daily_neuron_budget (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        utc_date TEXT NOT NULL,
        reserved_neurons INTEGER NOT NULL CHECK (reserved_neurons >= 0),
        exhausted INTEGER NOT NULL DEFAULT 0 CHECK (exhausted IN (0, 1))
      )
    `);
  }

  async fetch(request) {
    const url = new URL(request.url);
    if (url.pathname === "/status" && request.method === "GET") {
      const utcDate = new Date().toISOString().slice(0, 10);
      this.resetForDate(utcDate);
      const state = this.getBudgetState(utcDate);
      const exhausted =
        Boolean(state.exhausted) ||
        state.reserved_neurons + RESERVATION_NEURONS > DAILY_NEURON_BUDGET;
      return jsonResponse({ exhausted, utc_date: utcDate });
    }

    if (url.pathname === "/exhausted" && request.method === "POST") {
      const utcDate = new Date().toISOString().slice(0, 10);
      this.resetForDate(utcDate);
      this.sql.exec(
        `INSERT INTO daily_neuron_budget (id, utc_date, reserved_neurons, exhausted)
         VALUES (1, ?, 0, 1)
         ON CONFLICT(id) DO UPDATE SET exhausted = 1`,
        utcDate,
      );
      return jsonResponse({ exhausted: true, utc_date: utcDate });
    }

    if (url.pathname !== "/reserve" || request.method !== "POST") {
      return jsonResponse({ error: { code: "not_found" } }, 404);
    }

    const utcDate = new Date().toISOString().slice(0, 10);
    this.resetForDate(utcDate);
    const currentState = this.getBudgetState(utcDate);
    if (currentState.exhausted) {
      return jsonResponse({ allowed: false, exhausted: true, reserved_neurons: currentState.reserved_neurons, daily_budget_neurons: DAILY_NEURON_BUDGET, utc_date: utcDate }, 429);
    }
    const reservation = this.sql
      .exec(
        `INSERT INTO daily_neuron_budget (id, utc_date, reserved_neurons, exhausted)
         VALUES (1, ?, ?, 0)
         ON CONFLICT(id) DO UPDATE SET
           utc_date = excluded.utc_date,
           reserved_neurons = CASE
             WHEN daily_neuron_budget.utc_date = excluded.utc_date
               THEN daily_neuron_budget.reserved_neurons + excluded.reserved_neurons
             ELSE excluded.reserved_neurons
           END,
           exhausted = 0
         WHERE daily_neuron_budget.utc_date <> excluded.utc_date
            OR daily_neuron_budget.reserved_neurons + excluded.reserved_neurons <= ?
         RETURNING reserved_neurons`,
        utcDate,
        RESERVATION_NEURONS,
        DAILY_NEURON_BUDGET,
      )
      .toArray()[0];

    if (reservation) {
      return jsonResponse({
        allowed: true,
        reserved_neurons: reservation.reserved_neurons,
        daily_budget_neurons: DAILY_NEURON_BUDGET,
        utc_date: utcDate,
      });
    }

    const existing = this.sql
      .exec(
        "SELECT reserved_neurons FROM daily_neuron_budget WHERE id = 1 AND utc_date = ?",
        utcDate,
      )
      .toArray()[0];
    return jsonResponse(
      {
        allowed: false,
        reserved_neurons: existing?.reserved_neurons ?? 0,
        daily_budget_neurons: DAILY_NEURON_BUDGET,
        utc_date: utcDate,
      },
      429,
    );
  }

  resetForDate(utcDate) {
    this.sql.exec(
      `UPDATE daily_neuron_budget
       SET utc_date = ?, reserved_neurons = 0, exhausted = 0
       WHERE id = 1 AND utc_date <> ?`,
      utcDate,
      utcDate,
    );
  }

  getBudgetState(utcDate) {
    return this.sql.exec(
      "SELECT reserved_neurons, exhausted FROM daily_neuron_budget WHERE id = 1 AND utc_date = ?",
      utcDate,
    ).toArray()[0] ?? { reserved_neurons: 0, exhausted: 0 };
  }
}
