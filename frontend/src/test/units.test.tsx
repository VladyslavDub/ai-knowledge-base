import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AnswerText } from "../features/chat/AnswerText";
import { formatBytes, formatRelative, validateUploadFile } from "../lib/format";
import { citation } from "./utils";

describe("AnswerText", () => {
  it("renders lists, bold text and citation buttons, and never raw HTML", async () => {
    const onCite = vi.fn();
    render(
      <AnswerText
        content={"Key points:\n- Returns within **30 days** [1]\n- Water damage isn't covered [2]\n\n<img src=x onerror=alert(1)>"}
        citations={[citation]}
        onCite={onCite}
      />,
    );

    expect(screen.getAllByRole("listitem")).toHaveLength(2);
    expect(screen.getByText("30 days").tagName).toBe("STRONG");
    // [2] has no matching citation, so it is dropped instead of becoming a dead link.
    expect(screen.getAllByRole("button")).toHaveLength(1);
    expect(screen.getByText("<img src=x onerror=alert(1)>")).toBeInTheDocument();
    expect(document.querySelector("img")).toBeNull();

    await userEvent.click(screen.getByRole("button", { name: "Source 1: Handbook.pdf, page 3" }));
    expect(onCite).toHaveBeenCalledWith(1);
  });
});

describe("format helpers", () => {
  it("formats sizes", () => {
    expect(formatBytes(512)).toBe("512 B");
    expect(formatBytes(2048)).toBe("2 KB");
    expect(formatBytes(3.5 * 1024 * 1024)).toBe("3.5 MB");
  });

  it("formats relative dates", () => {
    const now = Date.parse("2026-12-01T12:00:00Z");
    expect(formatRelative("2026-12-01T11:59:50Z", now)).toBe("just now");
    expect(formatRelative("2026-12-01T11:55:00Z", now)).toBe("5 minutes ago");
    expect(formatRelative("2026-11-30T12:00:00Z", now)).toBe("yesterday");
  });

  it("accepts PDF and TXT up to the size limit only", () => {
    const file = (name: string, size: number) => new File([new Uint8Array(size)], name);
    expect(validateUploadFile(file("a.pdf", 10))).toBeNull();
    expect(validateUploadFile(file("A.TXT", 10))).toBeNull();
    expect(validateUploadFile(file("a.docx", 10))).toMatch(/only PDF and TXT/);
    expect(validateUploadFile(file("a.pdf", 0))).toMatch(/is empty/);
    expect(validateUploadFile(file("a.pdf", 11 * 1024 * 1024))).toMatch(/larger than 10 MB/);
  });
});
