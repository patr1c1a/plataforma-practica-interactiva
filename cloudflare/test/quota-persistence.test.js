import { env } from "cloudflare:workers";
import { describe, expect, it } from "vitest";
import quotaWorker from "../src/index.js";

function reserve() {
  return quotaWorker.fetch(
    new Request("https://quota.test/v1/reservations", {
      method: "POST",
      headers: { Authorization: "Bearer local-development-secret" },
    }),
    env,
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
