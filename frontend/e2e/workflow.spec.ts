import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";

const fx = (n: string) => path.join(__dirname, ".fixtures", n);
test.describe.configure({ mode: "serial" });

let page: Page;
let meetingUrl = "";

/** Reads one entry out of a .docx (zip) without extra dependencies. */
function zipEntry(buf: Buffer, name: string): string | null {
  const eocd = buf.lastIndexOf(Buffer.from([0x50, 0x4b, 0x05, 0x06]));
  if (eocd < 0) return null;
  let off = buf.readUInt32LE(eocd + 16);
  for (let i = 0, n = buf.readUInt16LE(eocd + 10); i < n; i++) {
    const method = buf.readUInt16LE(off + 10), csize = buf.readUInt32LE(off + 20);
    const nlen = buf.readUInt16LE(off + 28), xlen = buf.readUInt16LE(off + 30), clen = buf.readUInt16LE(off + 32);
    const local = buf.readUInt32LE(off + 42);
    if (buf.subarray(off + 46, off + 46 + nlen).toString() === name) {
      const start = local + 30 + buf.readUInt16LE(local + 26) + buf.readUInt16LE(local + 28);
      const raw = buf.subarray(start, start + csize);
      return (method === 8 ? zlib.inflateRawSync(raw) : raw).toString("utf8");
    }
    off += 46 + nlen + xlen + clen;
  }
  return null;
}

/** Downloads a DOCX, checks it is a real OOXML package (not a renamed PDF) and returns its visible text. */
async function expectDocx(p: Page, click: () => Promise<void>, nameHint: RegExp): Promise<string> {
  const [dl] = await Promise.all([p.waitForEvent("download"), click()]);
  expect(dl.suggestedFilename()).toMatch(nameHint);
  expect(dl.suggestedFilename()).toMatch(/\.docx$/);
  const buf = fs.readFileSync((await dl.path())!);
  expect(buf.subarray(0, 2).toString()).toBe("PK"); // OOXML zip container
  expect(zipEntry(buf, "[Content_Types].xml")).toContain("wordprocessingml.document.main+xml");
  const xml = zipEntry(buf, "word/document.xml");
  expect(xml, "word/document.xml present").not.toBeNull();
  expect(xml).toMatch(/<w:p[ >]/); // real, editable paragraphs
  return xml!.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
}

test.beforeAll(async ({ browser }) => { page = await (await browser.newContext({ acceptDownloads: true })).newPage(); });
test.afterAll(async () => { await page.context().close(); });

test("1 dashboard loads with empty state", async () => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
  await expect(page.getByText("No meetings yet")).toBeVisible();
  await expect(page.getByTestId("stat-meetings")).toHaveText("0");
  await page.screenshot({ path: "test-results/shots/dashboard-empty.png", fullPage: true });
});

test("2 navigates to upload", async () => {
  await page.getByRole("link", { name: "Upload recording" }).first().click();
  await expect(page).toHaveURL(/\/upload$/);
  await expect(page.getByRole("heading", { name: "Upload recording" })).toBeVisible();
});

test("4 invalid uploads are rejected (client and server side)", async () => {
  const input = page.getByTestId("file-input");
  await input.setInputFiles(fx("malware.exe"));
  await expect(page.getByRole("alert").filter({ hasText: "not a supported format" })).toBeVisible();
  // Passes the extension check but fails the signature check on the server.
  await input.setInputFiles(fx("fake-video.mp4"));
  await page.getByLabel("Meeting title").fill("Bad file");
  await page.getByRole("button", { name: "Upload and transcribe" }).click();
  await expect(page.getByTestId("upload-error")).toContainText("do not match a supported");
  // Right signature, unreadable body.
  await input.setInputFiles(fx("corrupt.wav"));
  await page.getByRole("button", { name: "Upload and transcribe" }).click();
  await expect(page.getByTestId("upload-error")).toContainText(/corrupted|could not be read/);
  await page.screenshot({ path: "test-results/shots/upload-error.png" });
});

test("form validation requires a file and title", async () => {
  await page.goto("/upload");
  await page.getByRole("button", { name: "Upload and transcribe" }).click();
  await expect(page.getByText("Choose a recording to upload.")).toBeVisible();
  await expect(page.getByText("Enter a meeting title.")).toBeVisible();
});

test("3+5 uploads a valid recording and shows processing status", async () => {
  await page.getByTestId("file-input").setInputFiles(fx("standup.wav"));
  await expect(page.getByTestId("selected-file")).toContainText("standup.wav");
  await page.getByLabel("Meeting title").fill("Weekly Sync");
  await page.getByLabel("Description (optional)").fill("Roadmap review");
  await page.getByRole("button", { name: "Upload and transcribe" }).click();
  await expect(page).toHaveURL(/\/meetings\/[0-9a-f]{32}$/);
  meetingUrl = page.url();
  await expect(page.getByTestId("processing-panel")).toBeVisible();
  await expect(page.getByRole("progressbar")).toBeVisible();
  await page.screenshot({ path: "test-results/shots/processing.png" });
  await expect(page.getByTestId("status-badge")).toHaveAttribute("data-status", "transcribed", { timeout: 30_000 });
});

test("6+7 transcript shows speakers and timestamps", async () => {
  await page.getByRole("link", { name: /^Transcript/ }).click();
  await expect(page.getByRole("heading", { name: "Transcript", exact: true })).toBeVisible();
  const segs = page.getByTestId("segment");
  await expect(segs).toHaveCount(5);
  await expect(page.getByTestId("timestamp").nth(1)).toHaveText("00:00:07");
  await expect(page.getByLabel("Speaker for passage at 00:00:00")).toHaveValue("SPEAKER_00");
  await expect(page.getByLabel("Name for SPEAKER_00")).toHaveValue("Speaker 1");
  await expect(page.getByText("Check wording")).toBeVisible(); // uncertain segment flagged
  await page.screenshot({ path: "test-results/shots/transcript.png", fullPage: true });
});

test("transcript search highlights matches", async () => {
  await page.getByLabel("Search transcript").fill("timeline");
  await expect(page.getByRole("status").filter({ hasText: "1 match" })).toBeVisible();
  await page.getByLabel("Search transcript").fill("");
});

test("8 edits, renames speakers, saves, and restores original", async () => {
  const save = page.getByTestId("save-transcript");
  await expect(save).toBeDisabled();
  await page.getByLabel("Name for SPEAKER_00").fill("Alice");
  await page.getByLabel("Text at 00:00:00").fill("We need to review the project timeline today.");
  await expect(save).toBeEnabled();
  await save.click();
  await expect(page.getByText("Transcript saved")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Text at 00:00:00")).toHaveValue("We need to review the project timeline today.");
  await expect(page.getByLabel("Name for SPEAKER_00")).toHaveValue("Alice");
  await page.getByRole("button", { name: "Restore original" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Restore original" }).click();
  await expect(page.getByLabel("Text at 00:00:00")).toHaveValue(/review the project timeline before the next release/);
});

test("9 generates and views a meeting summary", async () => {
  await page.goto(`${meetingUrl}/notes`);
  await expect(page.getByText("No meeting notes yet")).toBeVisible();
  await page.getByLabel("Summary format").selectOption("detailed");
  await page.getByTestId("generate-summary").click();
  await expect(page.getByLabel("Executive summary")).not.toHaveValue("", { timeout: 15_000 });
  await expect(page.getByTestId("actions").locator("textarea").first()).toBeVisible();
  // Fidelity: only names actually spoken appear as assignees.
  const assignees = await page.locator('input[aria-label^="Assignee"]').evaluateAll((els) => els.map((e) => (e as HTMLInputElement).value));
  expect(assignees).toContain("Alice");
  expect(assignees.filter((a) => a !== "Alice" && a !== "Not specified")).toEqual([]);
  await page.screenshot({ path: "test-results/shots/notes.png", fullPage: true });
});

test("10 edits and saves meeting notes", async () => {
  await page.getByLabel("Executive summary").fill("Edited executive summary.");
  await page.getByLabel("Meeting title").fill("Weekly Sync (final)");
  await page.getByLabel("Attendees").fill("Alice, Bob");
  await page.getByRole("button", { name: "Add action item" }).click();
  await page.getByLabel(/^Task 2/).fill("Send the minutes");
  await page.getByTestId("save-notes").click();
  await expect(page.getByText("Meeting notes saved")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Executive summary")).toHaveValue("Edited executive summary.");
  await expect(page.getByLabel("Attendees")).toHaveValue("Alice, Bob");
});

test("10b action items can be edited and removed", async () => {
  await page.goto(`${meetingUrl}/notes`);
  await expect(page.getByLabel("Task 2")).toHaveValue("Send the minutes");
  await page.getByLabel("Task 2").fill("Send the minutes to the team");
  await page.getByLabel("Status 2").selectOption("In progress");
  await page.getByTestId("save-notes").click();
  await expect(page.getByText("Meeting notes saved")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Task 2")).toHaveValue("Send the minutes to the team");
  await expect(page.getByLabel("Status 2")).toHaveValue("In progress");
  // remove a throwaway third item, keeping the earlier ones for the exports below
  const removeButtons = page.getByRole("button", { name: /^Remove action item/ });
  await expect(removeButtons).toHaveCount(3); // 2 generated + the one added in test 10
  await page.getByRole("button", { name: "Add action item" }).click();
  await expect(removeButtons).toHaveCount(4);
  await page.getByLabel("Task 4", { exact: true }).fill("Temporary item");
  await removeButtons.nth(3).click();
  await expect(removeButtons).toHaveCount(3);
  await expect(page.getByLabel("Task 4", { exact: true })).toHaveCount(0);
  await page.getByTestId("save-notes").click();
  await expect(page.getByText("Meeting notes saved")).toBeVisible();
});

test("11-13 exports transcript, notes and combined DOCX with real content", async () => {
  await page.goto(meetingUrl);
  const transcript = await expectDocx(page, () => page.getByTestId("export-transcript").click(), /Transcript/);
  expect(transcript).toContain("review the project timeline");
  expect(transcript).toMatch(/00:00:0\d/);
  const notes = await expectDocx(page, () => page.getByTestId("export-notes").click(), /Minutes/);
  expect(notes).toContain("Edited executive summary.");
  expect(notes).toContain("Send the minutes to the team");
  expect(notes).not.toContain("Temporary item");
  const combined = await expectDocx(page, () => page.getByTestId("export-combined").click(), /Transcript/);
  expect(combined).toContain("Edited executive summary.");
  expect(combined).toContain("review the project timeline");
});

test("14-16 email composition validates addresses and attachments", async () => {
  await page.getByRole("link", { name: /^Email/ }).click();
  await expect(page.getByLabel("Subject")).toHaveValue(/^Meeting Minutes — Weekly Sync \(final\) — /);
  await expect(page.getByLabel("Message")).toHaveValue(/Please find attached the transcript and meeting notes/);
  await page.getByRole("button", { name: "Review and send" }).click();
  await expect(page.getByText("Enter at least one recipient.")).toBeVisible();
  await page.getByLabel("To", { exact: true }).fill("not-an-email");
  await page.getByRole("button", { name: "Review and send" }).click();
  await expect(page.getByText("Not a valid email address: not-an-email")).toBeVisible();
  await page.getByLabel("To", { exact: true }).fill("bob@example.com, carol@example.com");
  await page.getByLabel("Transcript (.docx)").uncheck();
  await page.getByLabel("Meeting notes (.docx)").uncheck();
  await page.getByRole("button", { name: "Review and send" }).click();
  await expect(page.getByText("Select at least one attachment.")).toBeVisible();
  await page.getByLabel("Transcript (.docx)").check();
  await page.getByLabel("Meeting notes (.docx)").check();
});

test("17 sends email through the mock SMTP server after confirmation", async ({ request }) => {
  await request.get("http://127.0.0.1:8126/reset");
  await page.getByLabel("Cc").fill("dave@example.com");
  await page.getByRole("button", { name: "Review and send" }).click();
  const confirm = page.getByTestId("confirm-details");
  await expect(confirm).toContainText("bob@example.com, carol@example.com");
  await expect(confirm).toContainText("Transcript.docx");
  await page.screenshot({ path: "test-results/shots/email-confirm.png" });
  await page.getByTestId("confirm-send").click();
  await expect(page.getByText("Email sent to 3 recipient(s)")).toBeVisible();
  const msgs = await (await request.get("http://127.0.0.1:8126/messages")).json();
  expect(msgs).toHaveLength(1);
  expect(msgs[0].to.sort()).toEqual(["bob@example.com", "carol@example.com", "dave@example.com"]);
  expect(msgs[0].attachments).toHaveLength(2);
  await expect(page.getByTestId("email-log")).toContainText("bob@example.com");
});

test("18 previous meetings appear in history and can be searched", async () => {
  await page.goto("/meetings");
  await expect(page.getByTestId("meeting-row")).toHaveCount(1);
  await expect(page.getByTestId("meeting-row")).toContainText("Weekly Sync (final)");
  await page.getByLabel("Search meetings").fill("zzz-nothing");
  await expect(page.getByText("No meetings match")).toBeVisible();
  await page.getByRole("button", { name: "Clear filters" }).click();
  await page.getByLabel("Filter by status").selectOption("failed");
  await expect(page.getByText("No meetings match")).toBeVisible();
  await page.getByLabel("Filter by status").selectOption("");
  await page.goto("/");
  await expect(page.getByTestId("stat-meetings")).toHaveText("1");
});

test("19 deletes a meeting and its data", async ({ request }) => {
  const id = meetingUrl.split("/").pop();
  await page.goto(meetingUrl);
  await page.getByRole("button", { name: "Delete meeting" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete meeting" }).click();
  await expect(page).toHaveURL(/\/meetings$/);
  await expect(page.getByText("No meetings yet")).toBeVisible();
  for (const p of ["", "/transcript", "/summary"]) {
    expect((await request.get(`http://127.0.0.1:3100/api/meetings/${id}${p}`)).status()).toBe(404);
  }
  const rec = path.resolve(__dirname, "..", "..", "backend", "storage-e2e", "recordings");
  expect(fs.readdirSync(rec)).toHaveLength(0);
});
