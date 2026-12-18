import { env } from "cloudflare:workers";
import { runInDurableObject } from "cloudflare:test";
import { describe, expect, it } from "vitest";
import quotaWorker from "../src/index.js";

const baseUrl = "https://quota.test/v1";
const durableObjectName = "error-explainer-daily-budget";
const testSecret = "test-only-secret";
const testEnv = { ...env, QUOTA_WORKER_SHARED_SECRET: testSecret };

function saveInteraction(sequence) {
  return quotaWorker.fetch(
    new Request(`${baseUrl}/interactions`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${testSecret}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        timestamp: `2026-12-18T12:00:${String(sequence % 60).padStart(2, "0")}Z`,
        exercise_identifier: "funciones/sumar",
        source_code: `def sumar_${sequence}(:\n    return 1`,
        error_summary: "SyntaxError: invalid syntax",
        explanation: {
          error_type: "invalid_syntax",
          meaning: "La definición de la función tiene un error de sintaxis.",
        },
        model_version: "llama-3.3-70b-instruct-fp8-fast",
        prompt_version: "1",
        schema_version: "1",
      }),
    }),
    testEnv,
  );
}

describe("best-effort interaction storage", () => {
  it("stores an interaction record without changing quota state", async () => {
    const response = await saveInteraction(1);
    const durableObjectId = env.DAILY_BUDGET.idFromName(durableObjectName);
    const durableObject = env.DAILY_BUDGET.get(durableObjectId);
    const stored = await runInDurableObject(durableObject, (_instance, state) =>
      state.storage.sql
        .exec("SELECT * FROM explainer_interactions")
        .toArray(),
    );
    const statusResponse = await quotaWorker.fetch(
      new Request(`${baseUrl}/status`, {
        headers: { Authorization: `Bearer ${testSecret}` },
      }),
      testEnv,
    );

    expect(response.status, await response.clone().text()).toBe(202);
    expect(stored).toHaveLength(1);
    expect(stored[0].source_code).toContain("sumar_1");
    expect(await statusResponse.json()).toMatchObject({ exhausted: false });
  });

  it("retains only the 200 most recent interaction records", async () => {
    for (let sequence = 1; sequence <= 201; sequence += 1) {
      const response = await saveInteraction(sequence);
      expect(response.status, await response.clone().text()).toBe(202);
    }

    const durableObjectId = env.DAILY_BUDGET.idFromName(durableObjectName);
    const durableObject = env.DAILY_BUDGET.get(durableObjectId);
    const records = await runInDurableObject(durableObject, (_instance, state) =>
      state.storage.sql
        .exec(
          "SELECT source_code FROM explainer_interactions ORDER BY id ASC",
        )
        .toArray(),
    );

    expect(records).toHaveLength(200);
    expect(records[0].source_code).toContain("sumar_2");
    expect(records.at(-1).source_code).toContain("sumar_201");
  });

  it("rejects interaction records without the shared secret", async () => {
    const response = await quotaWorker.fetch(
      new Request(`${baseUrl}/interactions`, { method: "POST" }),
      testEnv,
    );

    expect(response.status).toBe(401);
    expect(await response.json()).toEqual({
      error: { code: "unauthorized" },
    });
  });
});
