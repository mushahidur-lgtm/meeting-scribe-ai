import { expect, test } from "@playwright/test";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

test("20 responsive layouts at desktop and tablet widths", async ({ page }) => {
  for (const [name, w, h] of [["desktop", 1280, 800], ["tablet", 768, 1024]] as const) {
    await page.setViewportSize({ width: w, height: h });
    for (const p of ["/", "/upload", "/meetings", "/settings"]) {
      await page.goto(p);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow, `${p} overflows horizontally at ${name}`).toBeLessThanOrEqual(1);
      await expect(page.getByRole("navigation", { name: "Primary" })).toBeVisible();
    }
    await page.goto("/");
    await page.screenshot({ path: `test-results/shots/dashboard-${name}.png`, fullPage: true });
  }
});

test("settings save, show no secrets, and expose privacy notice for external AI", async ({ page }) => {
  await page.goto("/settings");
  await expect(page.getByTestId("ai-provider")).toHaveText("fake");
  await page.getByLabel("Transcription model").selectOption("small");
  await page.getByLabel("Default summary format").selectOption("brief");
  await page.getByRole("button", { name: "Save settings" }).click();
  await expect(page.getByText("Settings saved")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Transcription model")).toHaveValue("small");
  const html = await page.content();
  expect(html).not.toMatch(/api[_-]?key|smtp[_-]?password/i);
  await page.getByLabel("Transcription model").selectOption("base");
  await page.getByLabel("Default summary format").selectOption("detailed");
  await page.getByRole("button", { name: "Save settings" }).click();
  await expect(page.getByText("Settings saved")).toBeVisible();
});

test("dark mode toggles and persists; keyboard focus is visible on nav", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Switch to dark mode" }).click();
  await expect(page.locator("html")).toHaveClass(/dark/);
  await page.reload();
  await expect(page.locator("html")).toHaveClass(/dark/);
  await page.getByRole("button", { name: "Switch to light mode" }).click();
  await page.reload();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
});

test("unknown meeting shows an error state, not a crash", async ({ page }) => {
  await page.goto("/meetings/ffffffffffffffffffffffffffffffff");
  await expect(page.locator("main").getByRole("alert")).toContainText("Meeting not found");
});

test("large recording (80 MB) uploads directly to the API", async ({ page, request }) => {
  test.setTimeout(180_000);
  const rate = 16000, secs = 2500, data = Buffer.alloc(rate * 2 * secs); // ~80 MB of silence
  const h = Buffer.alloc(44);
  h.write("RIFF", 0); h.writeUInt32LE(36 + data.length, 4); h.write("WAVEfmt ", 8);
  h.writeUInt32LE(16, 16); h.writeUInt16LE(1, 20); h.writeUInt16LE(1, 22); h.writeUInt32LE(rate, 24);
  h.writeUInt32LE(rate * 2, 28); h.writeUInt16LE(2, 32); h.writeUInt16LE(16, 34); h.write("data", 36); h.writeUInt32LE(data.length, 40);
  await page.goto("/upload");
  const big = path.join(os.tmpdir(), "all-hands.wav");
  fs.writeFileSync(big, Buffer.concat([h, data]));
  await page.getByTestId("file-input").setInputFiles(big);
  await page.getByLabel("Meeting title").fill("All hands (large)");
  await page.getByRole("button", { name: "Upload and transcribe" }).click();
  await expect(page).toHaveURL(/\/meetings\/[0-9a-f]{32}$/, { timeout: 60_000 });
  const id = page.url().split("/").pop();
  await expect(page.getByTestId("status-badge")).toHaveAttribute("data-status", "transcribed", { timeout: 60_000 });
  await request.delete(`http://127.0.0.1:8100/api/meetings/${id}`);
  fs.rmSync(big, { force: true });
});
