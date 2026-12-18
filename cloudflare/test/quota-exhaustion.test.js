import { env } from "cloudflare:workers";
import { reset, runInDurableObject } from "cloudflare:test";
import { afterEach, describe, expect, it } from "vitest";
import quotaWorker from "../src/index.js";

const baseUrl = "https://quota.test/v1";
const durableObjectName = "error-explainer-daily-budget";
const testSecret = "test-only-secret";
const testEnv = { ...env, QUOTA_WORKER_SHARED_SECRET: testSecret };

afterEach(async () => {
  await reset();
});

function send(path, method = "GET") {
  return quotaWorker.fetch(
    new Request(`${baseUrl}${path}`, {
      method,
      headers: { Authorization: `Bearer ${testSecret}` },
    }),
    testEnv,
  );
}

function reserve() {
  return send("/reservations", "POST");
}

describe("daily Workers AI quota exhaustion", () => {
  it("reports that the daily provider quota is available before exhaustion", async () => {
    const response = await send("/status");

    expect(response.status).toBe(200);
    expect(await response.json()).toMatchObject({ exhausted: false });
  });

  it("marks the daily quota exhausted and rejects later reservations", async () => {
    const markResponse = await send("/exhausted", "POST");
    const statusResponse = await send("/status");
    const reservationResponse = await reserve();

    expect(markResponse.status).toBe(200);
    expect(statusResponse.status).toBe(200);
    expect(await statusResponse.json()).toMatchObject({ exhausted: true });
    expect(reservationResponse.status).toBe(429);
    expect(await reservationResponse.json()).toMatchObject({ allowed: false });
  });

  it("reports unavailable after the app budget cannot cover another reservation", async () => {
    const reservations = await Promise.all(
      Array.from({ length: 34 }, () => reserve()),
    );
    const statusResponse = await send("/status");
    const nextReservation = await reserve();

    expect(reservations.every((response) => response.status === 200)).toBe(true);
    expect(await statusResponse.json()).toMatchObject({ exhausted: true });
    expect(nextReservation.status).toBe(429);
  });

  it("clears the exhaustion flag when the UTC date changes", async () => {
    await send("/exhausted", "POST");

    const durableObjectId = env.DAILY_BUDGET.idFromName(durableObjectName);
    const durableObject = env.DAILY_BUDGET.get(durableObjectId);
    await runInDurableObject(durableObject, (_instance, state) => {
      state.storage.sql.exec(
        "UPDATE daily_neuron_budget SET utc_date = ? WHERE id = 1",
        "2000-01-01",
      );
    });

    const statusResponse = await send("/status");
    const reservationResponse = await reserve();

    expect(statusResponse.status).toBe(200);
    expect(await statusResponse.json()).toMatchObject({ exhausted: false });
    expect(reservationResponse.status).toBe(200);
    expect(await reservationResponse.json()).toMatchObject({ allowed: true });
  });
});
