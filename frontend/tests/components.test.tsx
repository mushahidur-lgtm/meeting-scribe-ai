import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Dropzone, validateFile } from "@/components/meeting/dropzone";
import { Ledger } from "@/components/meeting/ledger";
import { ListEditor } from "@/components/meeting/list-editor";
import { StatusBadge, WaveRibbon } from "@/components/status";
import { EmptyState, ErrorState } from "@/components/ui/feedback";
import type { Meeting } from "@/lib/types";

const file = (name: string, size = 10) => new File([new Uint8Array(size)], name);

describe("upload validation", () => {
  it("accepts supported formats case-insensitively", () => {
    for (const n of ["a.mp4", "a.MOV", "a.avi", "a.mkv", "a.mp3", "a.wav", "a.m4a", "a.webm"]) expect(validateFile(file(n), 5)).toBeNull();
  });
  it("rejects unsupported, empty and oversized files", () => {
    expect(validateFile(file("a.exe"), 5)).toMatch(/not a supported format/);
    expect(validateFile(file("a.wav", 0), 5)).toMatch(/empty/);
    expect(validateFile(file("a.wav", 6 * 1024 * 1024), 5)).toMatch(/larger than the 5 MB/);
  });
  it("shows the selected file and an accessible error", () => {
    const { rerender } = render(<Dropzone file={file("talk.mp4", 2_000_000)} onFile={() => {}} error={null} />);
    expect(screen.getByTestId("selected-file")).toHaveTextContent("talk.mp4");
    rerender(<Dropzone file={null} onFile={() => {}} error="Bad file" />);
    expect(screen.getByRole("alert")).toHaveTextContent("Bad file");
  });
  it("calls onFile when a file is chosen", () => {
    const onFile = vi.fn();
    render(<Dropzone file={null} onFile={onFile} error={null} />);
    fireEvent.change(screen.getByTestId("file-input"), { target: { files: [file("x.wav")] } });
    expect(onFile).toHaveBeenCalledOnce();
  });
});

describe("status components", () => {
  it("renders readable labels", () => {
    render(<StatusBadge status="completed" />);
    expect(screen.getByTestId("status-badge")).toHaveTextContent("Ready");
  });
  it("exposes progress to assistive tech", () => {
    render(<WaveRibbon progress={0.5} active label="Processing progress" />);
    expect(screen.getByRole("progressbar", { name: "Processing progress" })).toHaveAttribute("aria-valuenow", "50");
  });
});

describe("list editor", () => {
  it("adds, edits and removes items", async () => {
    const onChange = vi.fn();
    render(<ListEditor id="d" label="Decisions" items={["One"]} onChange={onChange} emptyHint="none" />);
    await userEvent.click(screen.getByRole("button", { name: /Add to decisions/i }));
    expect(onChange).toHaveBeenLastCalledWith(["One", ""]);
    await userEvent.click(screen.getByRole("button", { name: "Remove Decisions 1" }));
    expect(onChange).toHaveBeenLastCalledWith([]);
  });
  it("shows the empty hint", () => {
    render(<ListEditor id="d" label="Decisions" items={[]} onChange={() => {}} emptyHint="No decisions were stated." />);
    expect(screen.getByText("No decisions were stated.")).toBeInTheDocument();
  });
});

describe("meeting ledger", () => {
  const m: Meeting = {
    id: "abc", title: "Board review", original_filename: "board.mp4", recording_duration: 3600, meeting_date: "2026-01-05T00:00:00Z",
    description: null, language: "en", processing_status: "failed", progress: 0, status_detail: null, attendees: [],
    created_at: "2026-01-05T00:00:00Z", updated_at: "2026-01-05T00:00:00Z", has_transcript: false, has_summary: false,
  };
  it("lists title, filename, duration, status and availability", () => {
    render(<Ledger items={[m]} />);
    const row = screen.getByTestId("meeting-row");
    expect(row).toHaveAttribute("href", "/meetings/abc");
    expect(row).toHaveTextContent("Board review");
    expect(row).toHaveTextContent("board.mp4");
    expect(row).toHaveTextContent("1 h 0 min");
    expect(row).toHaveTextContent("Failed");
    expect(screen.getByLabelText(/Transcript not available, summary not available/)).toBeInTheDocument();
  });
});

describe("feedback states", () => {
  it("error state offers retry", async () => {
    const retry = vi.fn();
    render(<ErrorState message="Cannot reach the server." onRetry={retry} />);
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(retry).toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent("Cannot reach the server.");
  });
  it("empty state invites action", () => {
    render(<EmptyState title="No meetings yet" body="Upload one." action={<button>Go</button>} />);
    expect(screen.getByRole("button", { name: "Go" })).toBeInTheDocument();
  });
});
