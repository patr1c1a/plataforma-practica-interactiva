import { env } from "cloudflare:workers";
import { describe, expect, it } from "vitest";
import quotaWorker from "../src/index.js";

const reservationUrl = "https://quota.test/v1/reservations";
const authorization = "Bearer local-development-secret";

describe("daily Neurons quota Worker request checks", () => {
  it("rejects requests without the shared secret", async () => {
    const response = await quotaWorker.fetch(
      new Request(reservationUrl, { method: "POST" }),
      env,
    );

    expect(response.status).toBe(401);
    expect(await response.json()).toEqual({
      error: { code: "unauthorized" },
    });
  });

  it("rejects unsupported methods and paths", async () => {
    const methodResponse = await quotaWorker.fetch(
      new Request(reservationUrl, { method: "GET" }),
      env,
    );
    const pathResponse = await quotaWorker.fetch(
      new Request("https://quota.test/other", {
        method: "POST",
        headers: { Authorization: authorization },
      }),
      env,
    );

    expect(methodResponse.status).toBe(405);
    expect(pathResponse.status).toBe(404);
  });
});
