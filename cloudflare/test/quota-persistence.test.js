import { env } from "cloudflare:workers";
import { evictDurableObject, runInDurableObject } from "cloudflare:test";
import { describe, expect, it } from "vitest";
import quotaWorker from "../src/index.js";

const durableObjectName = "error-explainer-daily-budget";
const testEnv = { ...env, QUOTA_WORKER_SHARED_SECRET: "test-only-secret" };

function reserve() {
  return quotaWorker.fetch(
    new Request("https://quota.test/v1/reservations", {
      method: "POST",
      headers: { Authorization: "Bearer test-only-secret" },
    }),
    testEnv,
  );
}

describe("daily Neurons quota persistence", () => {
  it("persists reservations across eviction and resets on a new UTC date", async () => {
    const first = await reserve();
    const firstBody = await first.json();
    const durableObjectId = env.DAILY_BUDGET.idFromName(durableObjectName);
    const durableObject = env.DAILY_BUDGET.get(durableObjectId);

    await evictDurableObject(durableObject);

    const again = await reserve();
    const againBody = await again.json();

    expect(firstBody.allowed).toBe(true);
    expect(againBody.reserved_neurons).toBe(firstBody.reserved_neurons + 232);
    expect(againBody.utc_date).toBe(firstBody.utc_date);

    await runInDurableObject(durableObject, (_instance, state) => {
      state.storage.sql.exec(
        "UPDATE daily_neuron_budget SET utc_date = ? WHERE id = 1",
        "2000-01-01",
      );
    });

    const afterUtcReset = await reserve();
    const afterUtcResetBody = await afterUtcReset.json();

    expect(afterUtcResetBody.allowed).toBe(true);
    expect(afterUtcResetBody.reserved_neurons).toBe(232);
    expect(afterUtcResetBody.utc_date).not.toBe("2000-01-01");
  });
});
