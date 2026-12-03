import { fmtDuration, fmtTime, parseEmails } from "@/lib/utils";

describe("formatting", () => {
  it("formats timestamps as HH:MM:SS", () => {
    expect(fmtTime(0)).toBe("00:00:00");
    expect(fmtTime(75.9)).toBe("00:01:15");
    expect(fmtTime(3725)).toBe("01:02:05");
  });
  it("formats durations", () => {
    expect(fmtDuration(null)).toBe("–");
    expect(fmtDuration(42)).toBe("42 s");
    expect(fmtDuration(600)).toBe("10 min");
    expect(fmtDuration(5400)).toBe("1 h 30 min");
  });
});

describe("parseEmails", () => {
  it("splits on commas, semicolons and spaces and separates invalid", () => {
    const r = parseEmails("a@b.co, bad;c@d.org  e@f");
    expect(r.valid).toEqual(["a@b.co", "c@d.org"]);
    expect(r.invalid).toEqual(["bad", "e@f"]);
  });
  it("requires a literal dot before the TLD", () => {
    expect(parseEmails("a@bXcc").valid).toEqual([]);
    expect(parseEmails("a@mail.example.co.uk").valid).toEqual(["a@mail.example.co.uk"]);
  });
  it("rejects header-injection style input", () => {
    expect(parseEmails("a@b.co\nBcc:x@y.zz").valid).toEqual(["a@b.co"]);
  });
});

import { fmtDate } from "@/lib/utils";
describe("fmtDate", () => {
  it("does not shift the calendar day for a date stored as noon UTC", () => {
    expect(fmtDate("2026-03-05T12:00:00Z")).toBe("5 Mar 2026");
  });
});
