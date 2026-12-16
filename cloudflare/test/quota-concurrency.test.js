import { env } from "cloudflare:workers";
import { describe, expect, it } from "vitest";
import quotaWorker from "../src/index.js";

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

describe("daily Neurons quota reservations", () => {
  it("reserves the fixed maximum atomically under concurrent requests", async () => {
    const responses = await Promise.all(
      Array.from({ length: 40 }, () => reserve()),
    );
    const allowed = responses.filter((response) => response.status === 200);
    const rejected = responses.filter((response) => response.status === 429);

    expect(allowed).toHaveLength(34);
    expect(rejected).toHaveLength(6);
    const lastAllowed = await allowed.at(-1).json();
    const firstRejected = await rejected[0].json();
    expect(lastAllowed.reserved_neurons).toBe(7_888);
    expect(firstRejected.reserved_neurons).toBe(7_888);
    expect(firstRejected.allowed).toBe(false);
  });
});
