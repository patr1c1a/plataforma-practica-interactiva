import { env } from "cloudflare:workers";
import { describe, expect, it } from "vitest";
import quotaWorker from "../src/index.js";

const reservationUrl = "https://quota.test/v1/reservations";
const testSecret = "test-only-secret";
const testEnv = { ...env, QUOTA_WORKER_SHARED_SECRET: testSecret };
const authorization = `Bearer ${testSecret}`;

describe("daily Neurons quota Worker request checks", () => {
  it("rejects requests without the shared secret", async () => {
    const response = await quotaWorker.fetch(
      new Request(reservationUrl, { method: "POST" }),
      testEnv,
    );

    expect(response.status).toBe(401);
    expect(await response.json()).toEqual({
      error: { code: "unauthorized" },
    });
  });

  it("rejects unsupported methods and paths", async () => {
    const methodResponse = await quotaWorker.fetch(
      new Request(reservationUrl, { method: "GET" }),
      testEnv,
    );
    const pathResponse = await quotaWorker.fetch(
      new Request("https://quota.test/other", {
        method: "POST",
        headers: { Authorization: authorization },
      }),
      testEnv,
    );

    expect(methodResponse.status).toBe(405);
    expect(pathResponse.status).toBe(404);
  });

  it("fails closed when the shared secret is not configured", async () => {
    const response = await quotaWorker.fetch(
      new Request(reservationUrl, {
        method: "POST",
        headers: { Authorization: authorization },
      }),
      env,
    );

    expect(response.status).toBe(503);
    expect(await response.json()).toEqual({
      error: { code: "not_configured" },
    });
  });
});
