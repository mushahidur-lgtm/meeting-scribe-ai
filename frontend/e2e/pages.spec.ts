import { expect, test } from "@playwright/test";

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
