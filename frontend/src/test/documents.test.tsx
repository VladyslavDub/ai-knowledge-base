import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { doc, mockApi, page, renderApp, workspaceRoutes } from "./utils";

const documentsPanel = async () => within(await screen.findByRole("region", { name: "Documents" }));

describe("documents panel", () => {
  it("shows each document's status and the reason a document failed", async () => {
    mockApi(
      workspaceRoutes({
        documents: [
          doc({ id: 1, title: "Handbook.pdf", status: "ready" }),
          doc({ id: 2, title: "Scan.pdf", status: "failed", error: "This PDF has no text layer (it may be a scan)." }),
        ],
      }),
    );
    renderApp("/w/2", { token: "t" });
    const panel = await documentsPanel();

    expect(await panel.findByText("Handbook.pdf")).toBeInTheDocument();
    expect(panel.getByText("Ready")).toBeInTheDocument();
    expect(panel.getByText("Failed")).toBeInTheDocument();
    expect(panel.getByText("This PDF has no text layer (it may be a scan).")).toBeInTheDocument();
    expect(panel.getByText("1 of 2 ready to answer")).toBeInTheDocument();
  });

  it("uploads a file and polls until it is ready", async () => {
    // After the upload, each status check moves the document one step: processing, then ready.
    let checksAfterUpload: number | null = null;
    const uploaded = doc({ id: 5, title: "Policy.txt", file_type: "txt", status: "pending", is_busy: true, page_count: null });
    const routes = workspaceRoutes({ documents: [] }).filter((r) => !r.path.test("/api/workspaces/2/documents/"));
    const calls = mockApi([
      ...routes,
      {
        method: "GET",
        path: /\/api\/workspaces\/2\/documents\/$/,
        handler: () => {
          if (checksAfterUpload === null) return { json: page([]) };
          checksAfterUpload += 1;
          const processing = checksAfterUpload === 1;
          return { json: page([{ ...uploaded, status: processing ? "processing" : "ready", is_busy: processing }]) };
        },
      },
      {
        method: "POST",
        path: /\/api\/workspaces\/2\/documents\/$/,
        handler: () => {
          checksAfterUpload = 0;
          return { status: 201, json: uploaded };
        },
      },
    ]);
    renderApp("/w/2", { token: "t" });
    const panel = await documentsPanel();
    expect(await panel.findByText("Drop files here or browse")).toBeInTheDocument();

    const file = new File(["Refunds within 30 days."], "Policy.txt", { type: "text/plain" });
    await userEvent.upload(panel.getByTestId("file-input"), file);

    expect(await panel.findByText("Policy.txt")).toBeInTheDocument();
    const upload = calls.find((c) => c.method === "POST");
    expect(upload?.body).toBeInstanceOf(FormData);
    expect((upload?.body as FormData).get("file")).toBe(file);

    // Statuses refresh on their own while the document is being processed.
    expect(await panel.findByText("Ready", {}, { timeout: 8000 })).toBeInTheDocument();
  }, 12000);

  it("rejects unsupported files before uploading", async () => {
    const calls = mockApi(workspaceRoutes({ documents: [] }));
    renderApp("/w/2", { token: "t" });
    const panel = await documentsPanel();
    await panel.findByText("Drop files here or browse");

    const file = new File(["x"], "notes.docx", { type: "application/msword" });
    await userEvent.upload(panel.getByTestId("file-input"), file, { applyAccept: false });

    expect(await panel.findByText("notes.docx: only PDF and TXT files are supported.")).toBeInTheDocument();
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("shows the server's reason when an upload is rejected", async () => {
    mockApi([
      ...workspaceRoutes({ documents: [] }),
      {
        method: "POST",
        path: /\/api\/workspaces\/2\/documents\/$/,
        handler: () => ({ status: 400, json: { file: ["The file is not a valid PDF."] } }),
      },
    ]);
    renderApp("/w/2", { token: "t" });
    const panel = await documentsPanel();
    await panel.findByText("Drop files here or browse");

    await userEvent.upload(panel.getByTestId("file-input"), new File(["%PDF fake"], "fake.pdf", { type: "application/pdf" }));
    expect(await panel.findByText("fake.pdf: The file is not a valid PDF.")).toBeInTheDocument();
  });

  it("deletes a document after confirmation", async () => {
    const calls = mockApi([
      ...workspaceRoutes({ documents: [doc({ id: 7, title: "Old.pdf" })] }),
      { method: "DELETE", path: /\/api\/workspaces\/2\/documents\/7\/$/, handler: () => ({ status: 204 }) },
    ]);
    renderApp("/w/2", { token: "t" });
    const panel = await documentsPanel();
    await panel.findByText("Old.pdf");

    await userEvent.click(panel.getByRole("button", { name: "Actions for Old.pdf" }));
    await userEvent.click(panel.getByRole("button", { name: "Delete" }));
    await userEvent.click(screen.getByRole("button", { name: "Delete document" }));

    await waitFor(() => expect(panel.queryByText("Old.pdf")).not.toBeInTheDocument());
    expect(calls.some((c) => c.method === "DELETE")).toBe(true);
  });
});
