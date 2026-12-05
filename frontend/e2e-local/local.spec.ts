import { expect, test, type Page } from "@playwright/test";
import os from "node:os";
import path from "node:path";

const WEB = process.env.LOCAL_WEB ?? "http://localhost:3000";
const API = process.env.LOCAL_API ?? "http://localhost:8000";
const PASSWORD = process.env.LOCAL_ADMIN_PASSWORD ?? "";
const fx = (n: string) => path.join(__dirname, "..", "e2e", ".fixtures", n);

test.skip(!PASSWORD, "set LOCAL_ADMIN_PASSWORD to the ADMIN_PASSWORD the stack was started with");
test.describe.configure({ mode: "serial" });

let meetingUrl = "";
let page: Page; // one browser context for the whole journey, so the session cookie persists
test.beforeAll(async ({ browser }) => { page = await (await browser.newContext({ acceptDownloads: true })).newPage(); });
test.afterAll(async () => { await page.context().close(); });

test("API refuses unauthenticated access but reports that auth is required", async ({ request }) => {
  expect((await request.get(`${API}/api/meetings`)).status()).toBe(401);
  expect(await (await request.get(`${API}/api/auth/me`)).json()).toMatchObject({ auth_required: true, authenticated: false });
  expect((await request.get(`${API}/api/health`)).ok()).toBeTruthy();
});

test("CORS allows only the local web origin, with credentials", async ({ request }) => {
  const ok = await request.get(`${API}/api/health`, { headers: { Origin: WEB } });
  expect(ok.headers()["access-control-allow-origin"]).toBe(WEB);
  expect(ok.headers()["access-control-allow-credentials"]).toBe("true");
  const evil = await request.get(`${API}/api/health`, { headers: { Origin: "http://evil.example" } });
  expect(evil.headers()["access-control-allow-origin"]).toBeUndefined();
  const alt = await request.get(`${API}/api/health`, { headers: { Origin: WEB.replace("localhost", "127.0.0.1") } });
  expect(alt.headers()["access-control-allow-origin"]).toBeUndefined();
});

test("services listen on loopback only", async () => {
  const external = Object.values(os.networkInterfaces()).flat().find((i) => i && i.family === "IPv4" && !i.internal);
  test.skip(!external, "no non-loopback IPv4 interface on this machine");
  for (const port of [new URL(WEB).port, new URL(API).port]) {
    const res = await fetch(`http://${external!.address}:${port}/`, { signal: AbortSignal.timeout(4000) }).then(() => "reachable", () => "refused");
    expect(res, `port ${port} must not be reachable on ${external!.address}`).toBe("refused");
  }
});

test("login, then a direct upload to the API carries the session cookie", async () => {
  await page.goto("/");
  await expect(page).toHaveURL(/\/login$/);
  await page.getByLabel("Password").fill("definitely-wrong");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("Incorrect password")).toBeVisible();
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();

  await page.goto("/upload");
  await page.getByTestId("file-input").setInputFiles(fx("standup.wav"));
  await page.getByLabel("Meeting title").fill("Local auth upload");
  const uploadReq = page.waitForRequest((r) => r.url() === `${API}/api/meetings/upload`);
  const uploadRes = page.waitForResponse((r) => r.url() === `${API}/api/meetings/upload`);
  await page.getByRole("button", { name: "Upload and transcribe" }).click();
  const req = await uploadReq;
  expect((await req.allHeaders()).cookie ?? "").toContain("ms_session=");
  expect((await uploadRes).status()).toBe(201);
  await expect(page).toHaveURL(/\/meetings\/[0-9a-f]{32}$/);
  meetingUrl = page.url();
  await expect(page.getByTestId("status-badge")).toHaveAttribute("data-status", "transcribed", { timeout: 40_000 });
});

test("worker output is usable: transcript, notes with the fake provider, DOCX", async () => {
  await page.goto(meetingUrl);
  await expect(page.getByTestId("status-badge")).toHaveAttribute("data-status", "transcribed");
  await page.getByRole("link", { name: /transcript/i }).first().click();
  await expect(page.getByTestId("timestamp").first()).toHaveText(/^\d\d:\d\d:\d\d$/);
  await page.goto(`${meetingUrl}/notes`);
  await page.getByTestId("generate-summary").click();
  await expect(page.getByLabel("Executive summary")).not.toHaveValue("", { timeout: 20_000 });
  await page.goto(meetingUrl);
  const [dl] = await Promise.all([page.waitForEvent("download"), page.getByTestId("export-combined").click()]);
  expect(dl.suggestedFilename()).toMatch(/\.docx$/);
});

test("deleting the meeting removes it", async ({ request }) => {
  await page.goto(meetingUrl);
  const id = meetingUrl.split("/").pop();
  await page.getByRole("button", { name: "Delete meeting" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete meeting" }).click();
  await expect(page).toHaveURL(/\/meetings$/);
  const cookies = await page.context().cookies(API);
  const res = await request.get(`${API}/api/meetings/${id}`, { headers: { Cookie: cookies.map((c) => `${c.name}=${c.value}`).join("; ") } });
  expect(res.status()).toBe(404);
});
