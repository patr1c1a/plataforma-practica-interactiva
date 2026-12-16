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

describe("daily Neurons quota persistence", () => {
  it("keeps a reservation for later requests on the same UTC date", async () => {
    const first = await reserve();
    const firstBody = await first.json();
    const again = await reserve();
    const againBody = await again.json();

    expect(firstBody.allowed).toBe(true);
    expect(againBody.reserved_neurons).toBe(firstBody.reserved_neurons + 232);
    expect(againBody.utc_date).toBe(firstBody.utc_date);
  });
});
